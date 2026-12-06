import argparse
import json
from time import perf_counter
from pathlib import Path

import cv2                                   # MỚI
import numpy as np                           # MỚI
from paddleocr import PaddleOCR

from keywords import load_corpus, save_corpus
from serper_search import search_book
from metadata_extractor import extract_metadata, metadata_keywords
from ocr_recovery import recognize_cover, draw_result
from metadata_verifier import suggest_metadata
from query_builder import build_queries          # MỚI

def preprocess_image(image_path: Path, output_dir: Path) -> Path:   # MỚI
    """Phóng to 2x, chuyển xám, tăng tương phản. Lưu ra file tạm và trả về đường dẫn."""
    # Đọc bằng np.fromfile để không lỗi khi đường dẫn có ký tự tiếng Việt
    img = cv2.imdecode(np.fromfile(str(image_path), dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Không đọc được ảnh: {image_path}")
    img = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    out_path = output_dir / "tmp_pre.png"
    cv2.imwrite(str(out_path), clahe.apply(gray))
    return out_path


def main():
    parser = argparse.ArgumentParser(description="Tìm và nhận diện chữ trong hình ảnh bằng PaddleOCR")
    parser.add_argument("image", help="Đường dẫn tới file ảnh")
    parser.add_argument("--search", "-s", help="Từ hoặc cụm từ cần tìm")
    parser.add_argument("--lang", "-l", default="vi", help="Ngôn ngữ OCR (mặc định: vi)")
    parser.add_argument("--output", "-o", default="ocr_output", help="Thư mục lưu kết quả")
    parser.add_argument("--top-k", "-k", type=int, default=3,
                        help="Số từ khóa TF-IDF cần lấy, từ 2 đến 4 (mặc định: 3)")
    parser.add_argument("--min-score", type=float, default=0.6,
                        help="Ngưỡng độ tin cậy OCR để giữ lại dòng chữ (mặc định: 0.6)")
    parser.add_argument("--add-to-corpus", action="store_true",
                        help="Thêm văn bản của ảnh này vào corpus tham chiếu")
    parser.add_argument("--preprocess", action="store_true",
                        help="Bật OCR bổ sung khi thiếu thông tin (tương đương --recovery)")   # MỚI
    parser.add_argument("--google", "-g", action="store_true",
                        help="Tìm trên Google (Serper) bằng truy vấn đề xuất")             # MỚI
    parser.add_argument("--num-results", type=int, default=10,
                        help="Số kết quả Google cần lấy (mặc định: 10)")                 # MỚI
    parser.add_argument("--no-cache", action="store_true",
                        help="Không dùng cache kết quả Serper")                          # MỚI
    parser.add_argument("--single-pass", action="store_true", help="Disable multi-pass OCR")
    parser.add_argument("--recovery", action="store_true", help="Adaptive OCR, up to 3 passes")
    parser.add_argument("--ner", action="store_true", help="Enable optional NER")
    parser.add_argument("--max-side", type=int, choices=[960,1200,1400,1800,2200], default=1400)
    parser.add_argument("--max-queries", type=int, choices=range(1,6), default=1)
    parser.add_argument("--save-preview", action="store_true", help="Save annotated image")
    args = parser.parse_args()

    image_path = Path(args.image)
    if not image_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy ảnh: {image_path}")

    # MỚI: tạo thư mục output trước (vì cần lưu ảnh tiền xử lý vào đây)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    t0 = perf_counter()
    ocr = PaddleOCR(
        lang=args.lang,
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        enable_mkldnn=False,
    )

    # MỚI: chọn ảnh đầu vào cho OCR (ảnh gốc hoặc ảnh đã tiền xử lý)
    timings = {"model_seconds": round(perf_counter()-t0, 3)}
    corpus = load_corpus()
    recovery = (args.recovery or args.preprocess) and not args.single_pass
    results, img, warnings = recognize_cover(ocr, image_path, recovery=recovery, min_score=args.min_score, limit=args.max_side, corpus=corpus, stats=timings)
    for warning in warnings: print("OCR warning:", warning)
    if args.save_preview:
        cv2.imencode(".png", draw_result(img, results))[1].tofile(str(output_dir / "merged_ocr.png"))

    all_text = []
    matches = []

    for index, result in enumerate(results):

        texts = result.get("rec_texts", []) or []
        scores = result.get("rec_scores", []) or []

        for i, text in enumerate(texts):
            score = float(scores[i]) if i < len(scores) else None
            all_text.append(text)
            print(f"[{index + 1}.{i + 1}] {text}" + (f" (độ tin cậy: {score:.2%})" if score is not None else ""))

            if args.search:
                if args.search.casefold() in text.casefold():
                    matches.append({"text": text, "score": score})

    # Xử lý văn bản -> TF-IDF -> Keywords
    t0 = perf_counter()
    metadata = extract_metadata(results, corpus, args.min_score, (img.shape[1], img.shape[0]), use_ner=args.ner)
    keywords, doc = metadata_keywords(metadata, corpus, args.top_k)
    timings["metadata_seconds"] = round(perf_counter()-t0, 3)
    print("TF-IDF:", keywords)
    queries = build_queries(metadata, keywords)
    query = queries[0] if queries else ""
    print("Tên sách:", metadata["title"], "| Tác giả:", metadata["author"])
    print("Truy vấn đề xuất:", query)
    if args.add_to_corpus and doc and doc not in corpus:
        corpus.append(doc)
        save_corpus(corpus)
        print(f"Đã thêm vào corpus (tổng: {len(corpus)} tài liệu)")

    # MỚI: tìm trên Google bằng truy vấn đề xuất (dự phòng: từ khóa TF-IDF)
    google_query = None
    google_results = []
    attempted = []
    if args.google:
        # Dùng truy vấn đề xuất (build_query); nếu rỗng thì dự phòng bằng từ khóa TF-IDF
        google_query = query
        if not google_query:
            print("\nKhông có từ khóa hay truy vấn để tìm trên Google.")
        else:
            print("\nTruy vấn Google:", google_query)
            try:
                t0 = perf_counter()
                google_results, attempted = search_book(
                    metadata, queries, num=args.num_results, use_cache=not args.no_cache, max_queries=args.max_queries
                )
                timings["search_seconds"] = round(perf_counter()-t0, 3)
            except Exception as e:
                print("Lỗi khi gọi Serper:", e)
            if google_results:
                print("Kết quả Google:")
                for i, r in enumerate(google_results, 1):
                    print(f"{i}. {r['title']}\n   {r['link']}")
            else:
                print("Google không trả về kết quả nào.")

    suggestion = suggest_metadata(metadata, google_results)
    if suggestion:
        print("Tên sách đề xuất từ Google (chưa xác thực):", suggestion["title"])
    text_output = "\n".join(all_text)
    (output_dir / "ket_qua.txt").write_text(text_output, encoding="utf-8")

    summary = {
        "image": str(image_path.resolve()),
        "language": args.lang,
        "preprocessed": recovery,
        "timings": timings,     # MỚI
        "texts": all_text,
        "keywords": keywords,
        "query": query,
        "metadata": metadata,
        "metadata_suggestion": suggestion,
        "attempted_queries": attempted,
        "google_query": google_query,            # MỚI
        "google_results": google_results,        # MỚI
        "search": args.search,
        "matches": matches,
    }
    (output_dir / "ket_qua.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.search:
        print("\nKết quả tìm kiếm:")
        if matches:
            for match in matches:
                print(match["text"])
        else:
            print("Không tìm thấy từ hoặc cụm từ cần tìm.")

    print("Timings:", timings)
    print(f"\nĐã lưu kết quả tại thư mục: {output_dir.resolve()}")


if __name__ == "__main__":
    main()
