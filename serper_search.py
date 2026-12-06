import hashlib
import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

SERPER_URL = "https://google.serper.dev/search"
CACHE_DIR = Path("corpus/serper_cache")   # cache để không tốn credit khi chạy lại


def keywords_to_query(keywords: list[str], suffix: str = "sách") -> str:
    """['rừng', 'xanh', 'truyện'] -> 'rừng xanh truyện sách'."""
    return " ".join(keywords + ([suffix] if suffix else [])).strip()


def search_google(query: str, num: int = 10, use_cache: bool = True) -> list[dict]:
    """Gọi Serper, trả về list {title, link, snippet}. Lỗi mạng/thiếu key -> raise."""
    api_key = os.getenv("SERPER_API_KEY")
    if not api_key:
        raise RuntimeError("Thiếu SERPER_API_KEY trong file .env")

    cache_file = CACHE_DIR / (hashlib.md5(f"{query}|{num}".encode("utf-8")).hexdigest() + ".json")
    if use_cache and cache_file.is_file():
        return json.loads(cache_file.read_text(encoding="utf-8"))

    resp = requests.post(
        SERPER_URL,
        headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
        json={"q": query, "gl": "vn", "hl": "vi", "num": num},
        timeout=15,
    )
    resp.raise_for_status()
    results = [
        {"title": o.get("title"), "link": o.get("link"), "snippet": o.get("snippet")}
        for o in resp.json().get("organic", [])
    ]

    if use_cache:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return results


def search_book(metadata, queries, num=10, use_cache=True, max_queries=1):
    from result_ranker import rank_results
    collected={}; attempted=[]; ranked=[]
    for q in list(dict.fromkeys(queries))[:max(1,min(5,max_queries))]:
        results=search_google(q,num,use_cache)
        attempted.append(q)
        for r in results:
            if r.get('link'): collected.setdefault(r['link'],r)
        ranked=rank_results(collected.values(),metadata)
        if ranked and ranked[0]['strong_match']: break
    return ranked,attempted
