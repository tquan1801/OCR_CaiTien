"""OCR hàng loạt ảnh bìa trong một thư mục rồi thêm vào corpus TF-IDF.

Ví dụ: python batch_corpus.py anh_bia --preprocess
"""
import argparse
import tempfile
from pathlib import Path

from paddleocr import PaddleOCR

from keywords import build_document, extract_lines, load_corpus, save_corpus
from ocr_search import preprocess_image

EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def main():
    ap = argparse.ArgumentParser(description="Thêm nhiều ảnh bìa vào corpus TF-IDF")
    ap.add_argument("folder", help="Thư mục chứa ảnh bìa")
    ap.add_argument("--lang", "-l", default="vi")
    ap.add_argument("--min-score", type=float, default=0.6)
    ap.add_argument("--preprocess", action="store_true", help="Tiền xử lý ảnh như ocr_search.py")
    args = ap.parse_args()

    images = sorted(p for p in Path(args.folder).iterdir() if p.suffix.lower() in EXTS)
    if not images:
        raise SystemExit(f"Không có ảnh nào trong thư mục: {args.folder}")

    ocr = PaddleOCR(lang=args.lang, use_doc_orientation_classify=False,
                    use_doc_unwarping=False, use_textline_orientation=False,
                    enable_mkldnn=False)
    corpus, added = load_corpus(), 0

    with tempfile.TemporaryDirectory() as tmp:
        for i, img in enumerate(images, 1):
            try:
                src = preprocess_image(img, Path(tmp)) if args.preprocess else img
                results = list(ocr.predict(str(src)))
                doc, _ = build_document(extract_lines(results, args.min_score))
            except Exception as e:
                print(f"[{i}/{len(images)}] {img.name}: lỗi - {e}")
                continue
            if not doc:
                print(f"[{i}/{len(images)}] {img.name}: không đọc được chữ, bỏ qua")
            elif doc in corpus:
                print(f"[{i}/{len(images)}] {img.name}: đã có trong corpus")
            else:
                corpus.append(doc)
                added += 1
                print(f"[{i}/{len(images)}] {img.name}: đã thêm -> {doc[:60]}")

    save_corpus(corpus)
    print(f"\nThêm {added} tài liệu mới. Corpus hiện có {len(corpus)} tài liệu.")


if __name__ == "__main__":
    main()
