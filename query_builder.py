"""Produce at most one internal query; no exposed search budget or editor."""
import re
from keywords import supporting_author, tokenize_line


def _valid_isbn(value: str) -> bool:
    if len(value) == 13 and value.isdigit() and value.startswith(("978", "979")):
        return sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(value)) % 10 == 0
    if re.fullmatch(r"\d{9}[\dX]", value):
        return sum((10-i) * (10 if c == "X" else int(c)) for i, c in enumerate(value)) % 11 == 0
    return False


def build_query(metadata, keywords=None) -> str:
    """Anchor a single query on the complete OCR/user-selected title.

    The optional keywords argument is retained only for callers migrating from
    V2.5. It never replaces a missing title with a generic/brand-only query.
    The network layer converts accents immediately before calling Serper.
    """
    if metadata.get("can_search") is False:
        return ""
    isbn = re.sub(r"[\s-]", "", str(metadata.get("isbn") or "")).upper()
    if _valid_isbn(isbn):
        # A checksum-valid ISBN is usable even when the title remains unknown.
        return f'"{isbn}" sách'
    if metadata.get("status") == "insufficient":
        return ""
    title = " ".join(str(metadata.get("title") or "").replace('"', "").split())
    tokens = tokenize_line(title)
    if not tokens or set(tokens) <= {"sách", "sach", "book", "books"}:
        return ""
    author = supporting_author(metadata)
    parts = [title]
    if author and author.casefold() != title.casefold():
        parts.append(author)
    parts.append("sách")
    return " ".join(parts)


def build_queries(metadata, keywords=()):
    """Migration helper: returns [] or [one_query], never fallback queries."""
    query = build_query(metadata, keywords)
    return [query] if query else []
