"""Tải ảnh bìa sách hàng loạt qua Serper (Google Images API), tùy chọn nối thẳng vào corpus.

Ví dụ:
  python download_covers.py "bìa sách tiểu thuyết tiếng Việt" -n 100 -o anh_bia
  python download_covers.py "bìa sách Nhã Nam" -n 50 -o anh_bia --corpus --preprocess
"""
import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

IMAGES_URL = "https://google.serper.dev/images"
EXTS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/bmp": ".bmp"}
MIN_BYTES = 5 * 1024          # bỏ file quá nhỏ (icon, ảnh lỗi)


def fetch_image_urls(query: str, total: int) -> list[tuple[str, str | None]]:
    """Trả về list (imageUrl, thumbnailUrl) từ Serper, nhiều trang cho đến khi đủ."""
    key = os.getenv("SERPER_API_KEY")
    if not key:
        raise SystemExit("Thiếu SERPER_API_KEY trong file .env")
    items, seen, page = [], set(), 1
    while len(items) < total and page <= 10:
        r = requests.post(
            IMAGES_URL,
            headers={"X-API-KEY": key, "Content-Type": "application/json"},
            json={"q": query, "gl": "vn", "hl": "vi", "num": min(100, total), "page": page},
            timeout=20,
        )
        r.raise_for_status()
        batch = r.json().get("images", [])
        if not batch:
            break
        for it in batch:
            u = it.get("imageUrl")
            if u and u not in seen:
                seen.add(u)
                items.append((u, it.get("thumbnailUrl")))
        page += 1
    return items[:total]


def download(index: int, urls: tuple[str, str | None], out: Path) -> bool:
    """Thử ảnh gốc trước, lỗi thì dùng ảnh thu nhỏ."""
    for url in filter(None, urls):
        try:
            r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            ext = EXTS.get(r.headers.get("Content-Type", "").split(";")[0].lower())
            if ext and len(r.content) >= MIN_BYTES:
                (out / f"{index:03d}{ext}").write_bytes(r.content)
                return True
        except Exception:
            continue
    return False


def main():
    ap = argparse.ArgumentParser(description="Tải ảnh bìa sách qua Serper")
    ap.add_argument("query", help="Từ khóa tìm ảnh")
    ap.add_argument("-n", "--total", type=int, default=50, help="Số ảnh cần tải (mặc định 50)")
    ap.add_argument("-o", "--out", default="anh_bia", help="Thư mục lưu ảnh")
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--corpus", action="store_true", help="Chạy batch_corpus.py sau khi tải xong")
    ap.add_argument("--preprocess", action="store_true", help="Truyền --preprocess cho batch_corpus.py")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    start = len(list(out.iterdir())) + 1      # không ghi đè ảnh đã có

    items = fetch_image_urls(args.query, args.total)
    print(f"Serper trả về {len(items)} ảnh. Đang tải...")
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        ok = sum(ex.map(lambda p: download(p[0], p[1], out), enumerate(items, start)))
    print(f"Tải thành công {ok}/{len(items)} ảnh vào: {out.resolve()}")

    if args.corpus:
        cmd = [sys.executable, "batch_corpus.py", str(out)] + (["--preprocess"] if args.preprocess else [])
        print("\nChạy:", " ".join(cmd))
        subprocess.run(cmd, check=True)
    else:
        print("Nên xem lại thư mục, xóa ảnh không phải bìa sách rồi chạy: "
              f"python batch_corpus.py {out} --preprocess")


if __name__ == "__main__":
    main()
