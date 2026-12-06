"""Lightweight keyword phrases computed from the current cover only.

IDF is local: every nonempty OCR line in the current image is a document.
It is only a secondary ranking signal, not a learned language model. No
reference dataset is loaded, accumulated, or written to disk.
"""
from collections import Counter
from difflib import SequenceMatcher
from functools import lru_cache
import math
import re
import unicodedata


KNOWN_PUBLISHERS = (
    "nha nam", "kim dong", "alphabooks", "first news", "thai ha", "dong a",
    "omega plus", "1980 books", "skybooks", "bach viet", "pace books", "mcbooks",
)
PUBLISHER_MARKERS = ("nha xuat ban", "nxb")
# These words remain in title strings. They only receive less salience when
# choosing which *complete phrases* to present as keywords.
CONNECTORS = frozenset({
    "và", "của", "là", "có", "cho", "những", "các", "một", "được", "trong",
    "với", "để", "này", "khi", "từ", "như", "về", "không", "cũng", "đã",
    "qua", "trên", "dưới", "giữa", "the", "of", "and", "a", "an", "in", "to",
})


def clean_text(text: str) -> str:
    """Normalize for comparison/scoring; callers keep original title strings."""
    text = unicodedata.normalize("NFC", str(text)).casefold()
    return " ".join(re.findall(r"[^\W_]+", text, re.UNICODE))


@lru_cache(maxsize=4096)
def tokenize_line(text: str) -> tuple[str, ...]:
    """Retain short fragments, digits and function words; geometry assigns roles."""
    return tuple(clean_text(text).split())


def strip_accents(text: str) -> str:
    """Comparison form compatible with the existing metadata/ranking modules."""
    text = unicodedata.normalize(
        "NFD", str(text).replace("đ", "d").replace("Đ", "D")
    )
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9\s]", "", text.lower())


def is_publisher_line(plain: str) -> bool:
    words = plain.split()
    if not words:
        return False
    if words[0] == "nxb":
        return True
    return SequenceMatcher(None, " ".join(words[:3]), "nha xuat ban").ratio() >= .7


def local_tfidf_scores(documents) -> dict[str, float]:
    """Maximum per-line sublinear TF × smoothed local IDF for each token.

    IDF(t) = 1 + log((1 + number_of_lines) / (1 + lines_containing_t)).
    For one nonempty line IDF is exactly 1, so the result is TF only.
    Empty lines are ignored. No cross-image statistics or files are involved.
    """
    counts = [Counter(tokenize_line(str(text))) for text in documents if str(text).strip()]
    counts = [count for count in counts if count]
    if not counts:
        return {}
    document_frequency = Counter()
    for count in counts:
        document_frequency.update(count.keys())
    total = len(counts)
    scores = {}
    for count in counts:
        for token, frequency in count.items():
            idf = 1.0 + math.log((1.0 + total) / (1.0 + document_frequency[token]))
            value = (1.0 + math.log(frequency)) * idf
            scores[token] = max(scores.get(token, 0.0), value)
    return scores


def _text(value) -> str:
    return " ".join(str(value or "").split())


def _phrase_parts(metadata) -> list[str]:
    title = _text(metadata.get("title"))
    fragments = [_text(value) for value in metadata.get("title_fragments", ())]
    fragments = [value for value in fragments if value]
    # Editing the title must not accidentally reuse stale OCR fragments.
    if not fragments or clean_text(" ".join(fragments)) != clean_text(title):
        return [title] if title else []
    parts = []
    buffer = ""
    for fragment in fragments:
        words = tokenize_line(fragment)
        buffered = tokenize_line(buffer)
        if not buffer:
            buffer = fragment
        elif (len(buffered) < 3 or len(words) <= 1
              or buffered[-1] in CONNECTORS or words[0] in CONNECTORS):
            buffer += " " + fragment
        else:
            parts.append(buffer)
            buffer = fragment
    if buffer:
        # A final short fragment belongs to the preceding title phrase.
        if parts and len(tokenize_line(buffer)) < 3:
            parts[-1] += " " + buffer
        else:
            parts.append(buffer)
    return parts


def supporting_author(metadata) -> str:
    """Use OCR-supported text only; no spelling guesses or name dictionaries."""
    author = _text(metadata.get("author"))
    if author:
        return author
    candidate = _text(metadata.get("author_candidate"))
    evidence = metadata.get("author_evidence")
    if (candidate and metadata.get("status") == "needs_review"
            and evidence in {"compact_heading", "camelcase_heading", "layout_name", "split_name_with_translator"}):
        # The caller keeps this labelled as a candidate in the UI.
        return candidate
    return ""


def select_keyword_phrases(metadata) -> list[str]:
    """Select a variable count of coherent phrases, with no user-supplied k.

    Keep phrases covering at least 90% of the local phrase salience. This may
    keep one, several, or all phrases. Crucially, queries use the full selected
    title separately; this display selection never removes title words from it.
    """
    if metadata.get("can_search") is False or metadata.get("status") == "insufficient":
        return []
    parts = _phrase_parts(metadata)
    if not parts:
        return []
    docs = [line.get("text", "") for line in metadata.get("lines", ())
            if isinstance(line, dict) and line.get("label") in {
                "TITLE", "AUTHOR", "AUTHOR_CANDIDATE", "CANDIDATE", "FRAGMENT"
            }]
    scores = local_tfidf_scores(docs or metadata.get("title_fragments") or parts)
    weights = []
    for part in parts:
        tokens = tokenize_line(part)
        weight = sum(scores.get(t, 1.0) * (.2 if t in CONNECTORS else 1.0)
                     for t in tokens)
        weights.append(max(weight, .1))
    ranked_indices = sorted(range(len(parts)), key=lambda i: (-weights[i], i))
    target = .90 * sum(weights)
    chosen = set()
    retained = 0.0
    for index in ranked_indices:
        chosen.add(index)
        retained += weights[index]
        if retained >= target:
            break
    selected = [part for index, part in enumerate(parts) if index in chosen]
    author = supporting_author(metadata)
    if author and clean_text(author) not in {clean_text(value) for value in selected}:
        selected.append(author)
    return list(dict.fromkeys(selected))
