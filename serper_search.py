"""One Serper request per search action, with an optional on-disk response cache."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unicodedata

import requests
from dotenv import load_dotenv

from query_builder import build_query

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")
SERPER_URL = "https://google.serper.dev/search"
CACHE_DIR = PROJECT_ROOT / ".cache" / "serper"


def normalize_search_query(query: str) -> str:
    """Accent-free query only; OCR metadata and result text remain unchanged."""
    query = str(query or "").translate(str.maketrans({"đ": "d", "Đ": "D"}))
    query = unicodedata.normalize("NFD", query)
    characters = []
    latin_base = False
    for character in query:
        if unicodedata.combining(character):
            if latin_base:
                continue
        else:
            latin_base = "LATIN" in unicodedata.name(character, "")
        characters.append(character)
    # Keep non-Latin marks (e.g. Japanese dakuten) and compose them back.
    return " ".join(unicodedata.normalize("NFC", "".join(characters)).split())


def _valid_results(value):
    if not isinstance(value, list):
        return False
    return all(isinstance(item, dict) and isinstance(item.get("link"), str)
               and isinstance(item.get("title"), str) for item in value)


def _cache_write(path: Path, results) -> None:
    """Best effort cache: a permissions/disk error must not lose search results."""
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                         prefix="serper-", suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(results, handle, ensure_ascii=False, indent=2)
        temporary.replace(path)
    except OSError:
        pass
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def search_google(query: str, num: int = 10, use_cache: bool = True) -> list[dict]:
    """Send one normalized query, or return cached results/[] without HTTP."""
    query = normalize_search_query(query)
    if not query or query.casefold() in {"sach", "book", "books"}:
        return []
    num = max(1, min(20, int(num)))
    digest = hashlib.sha256(f"v252|vn|vi|{num}|{query}".encode("utf-8")).hexdigest()
    cache_file = CACHE_DIR / (digest + ".json")
    if use_cache:
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            if _valid_results(cached):
                return cached
        except (OSError, ValueError):
            pass
    api_key = os.getenv("SERPER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Thiếu SERPER_API_KEY. Hãy cấu hình khóa trong file .env.")
    response = requests.post(
        SERPER_URL,
        headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
        json={"q": query, "gl": "vn", "hl": "vi", "num": num},
        timeout=15,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("Serper trả dữ liệu không hợp lệ.")
    organic = payload.get("organic") or []
    if not isinstance(organic, list):
        raise ValueError("Danh sách kết quả Serper không hợp lệ.")
    results = [
        {"title": str(item.get("title") or ""),
         "link": item["link"], "snippet": str(item.get("snippet") or "")}
        for item in organic
        if isinstance(item, dict) and isinstance(item.get("link"), str)
        and item["link"].startswith(("https://", "http://"))
    ]
    if use_cache:
        _cache_write(cache_file, results)
    return results


def search_book(metadata, num=10, use_cache=True):
    """Exactly one logical query at most. No retries/fallback-query loop.

    Return (ranked_results, attempted_queries) for internal diagnostics. Cached
    searches issue no HTTP call. Insufficient metadata issues no query at all.
    """
    query = normalize_search_query(build_query(metadata))
    if not query:
        return [], []
    results = search_google(query, num=num, use_cache=use_cache)
    collected = {}
    for result in results:
        if result.get("link"):
            collected.setdefault(result["link"], result)
    from result_ranker import rank_results
    return rank_results(collected.values(), metadata), [query]
