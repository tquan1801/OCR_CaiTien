"""Command-line OCR and single-search pipeline. No persistent training data."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import cv2

from metadata_extractor import extract_metadata, metadata_keywords
from metadata_verifier import suggest_metadata
from ocr_recovery import draw_result, recognize_cover
from serper_search import search_book

APP_VERSION = "2.5.2"


def main():
    parser = argparse.ArgumentParser(description="Nhận diện và tìm sách từ ảnh bìa")
    parser.add_argument("image", help="Đường dẫn ảnh bìa")
    parser.add_argument("--lang", "-l", default="vi", help="Ngôn ngữ OCR")
    parser.add_argument("--output", "-o", default="ocr_output", help="Thư mục kết quả")
    parser.add_argument("--min-score", type=float, default=.6)
    parser.add_argument("--max-side", type=int, choices=[960, 1200, 1400, 1800, 2200], default=1400)
    parser.add_argument("--google", "-g", action="store_true", help="Tìm thông tin bằng một yêu cầu Serper")
    parser.add_argument("--num-results", type=int, choices=range(1, 21), default=10)
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--recovery", action="store_true", help="OCR bổ sung có điều kiện; tối đa 3 lượt")
    parser.add_argument("--preprocess", action="store_true", help="Tên cũ của --recovery")
    parser.add_argument("--single-pass", action="store_true", help="Ưu tiên OCR đúng 1 lượt")
    parser.add_argument("--ner", action="store_true", help="Bật Underthesea NER tùy chọn")
    parser.add_argument("--save-preview", action="store_true", help="Lưu ảnh đánh dấu vùng OCR")
    parser.add_argument("--search", "-s", help="Tìm chuỗi trong các dòng OCR (không gọi Google)")
    args = parser.parse_args()
    if not 0 <= args.min_score <= 1:
        parser.error("--min-score phải nằm trong [0, 1]")
    image_path = Path(args.image)
    if not image_path.is_file():
        parser.error(f"Không tìm thấy ảnh: {image_path}")
    from paddleocr import PaddleOCR
    started = perf_counter()
    model = PaddleOCR(
        lang=args.lang, use_doc_orientation_classify=False,
        use_doc_unwarping=False, use_textline_orientation=False,
        enable_mkldnn=False,
    )
    timings = {"model_seconds": round(perf_counter() - started, 3)}
    recovery = (args.recovery or args.preprocess) and not args.single_pass
    results, img, ocr_warnings = recognize_cover(
        model, image_path, recovery=recovery, min_score=args.min_score,
        limit=args.max_side, stats=timings,
    )
    image_size = [int(img.shape[1]), int(img.shape[0])]
    started = perf_counter()
    metadata = extract_metadata(
        results, min_score=args.min_score, image_size=image_size, use_ner=args.ner,
    )
    phrases = metadata_keywords(metadata)
    timings["metadata_seconds"] = round(perf_counter() - started, 3)
    print("Tên sách:", metadata.get("title") or "Chưa xác định")
    print("Tác giả:", metadata.get("author") or "Chưa xác nhận")
    if metadata.get("author_candidate"):
        print("Ứng viên tác giả:", metadata["author_candidate"])
    print("Cụm từ tự chọn:", " | ".join(phrases))
    for warning in ocr_warnings + metadata.get("warnings", []):
        print("Lưu ý:", warning)
    google_results = []
    if args.google and metadata.get("can_search", False):
        try:
            started = perf_counter()
            google_results, _attempted = search_book(
                metadata, num=args.num_results, use_cache=not args.no_cache,
            )
            timings["search_seconds"] = round(perf_counter() - started, 3)
        except Exception as exc:
            print("Không tìm kiếm được:", exc)
    elif args.google:
        print("Chưa đủ thông tin để tìm sách; hãy dùng ảnh rõ hơn hoặc sửa tên sách trong giao diện.")
    for index, result in enumerate(google_results, 1):
        print(f"{index}. {result.get('title', '')}\n   {result.get('link', '')}")
    suggestion = suggest_metadata(metadata, google_results)
    if suggestion:
        print("Tên đề xuất từ Google (cần xác nhận):", suggestion["title"])
    texts = [t for result in results for t in result.get("rec_texts", [])]
    matches = [t for t in texts if args.search and args.search.casefold() in t.casefold()]
    if args.search:
        print("Các dòng khớp:", matches)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    if args.save_preview:
        success, encoded = cv2.imencode(".png", draw_result(img, results))
        if success:
            encoded.tofile(str(output / "merged_ocr.png"))
    summary = {
        "version": APP_VERSION, "image": image_path.name, "image_size": image_size,
        "config": {"language": args.lang, "recovery": recovery, "use_ner": args.ner,
                   "max_side": args.max_side, "min_score": args.min_score},
        "results": results, "metadata": metadata, "keywords": phrases,
        "metadata_suggestion": suggestion, "google_results": google_results,
        "timings": timings, "warnings": ocr_warnings, "matches": matches,
    }
    (output / "ket_qua.txt").write_text("\n".join(texts), encoding="utf-8")
    (output / "ket_qua.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Thời gian:", timings)
    print("Đã lưu kết quả tại:", output.resolve())


if __name__ == "__main__":
    main()
