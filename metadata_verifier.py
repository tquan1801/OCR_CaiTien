"""Conservative metadata suggestions from existing Serper snippets; no network calls."""
import re
import unicodedata
from urllib.parse import urlsplit
from collections import defaultdict
from rapidfuzz import fuzz


def normalized(text):
    text = unicodedata.normalize('NFD', (text or '').casefold().replace('đ', 'd'))
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    return ' '.join(re.findall(r'[^\W_]+', text, re.UNICODE))


def title_similarity(a, b):
    a, b = normalized(a), normalized(b)
    x, y = a.replace(' ', ''), b.replace(' ', '')
    if not x or not y: return 0.0
    if re.findall(r'\d+', a) != re.findall(r'\d+', b): return 0.0
    if x == y: return 100.0
    if min(len(x), len(y)) < 7: return 0.0
    return fuzz.ratio(x, y)


def title_parts(heading):
    heading = (heading or '').strip()
    # Only take strings actually present in the heading; never generate spelling.
    chunks = re.split(r'\s+[–—-]\s+|\s*\|\s*|\s*»\s*|\s*•\s*', heading)
    candidates = list(chunks)
    # Keep internal spaced hyphens, e.g. Mác - Lênin.
    for i in range(min(len(chunks), 3)):
        for j in range(i+2, min(len(chunks), i+3)+1):
            pattern = r'\s+[–—-]\s+'.join(re.escape(c) for c in chunks[i:j])
            match = re.search(pattern, heading)
            if match: candidates.append(match.group())
    out = []
    for part in candidates:
        part = re.sub(r'^(?:mua sách|sách|book)\s*[:：]?\s+', '', part.strip(), flags=re.I)
        part = part.strip(' \t"“”«»')
        if part and len(part) <= 180 and len(part.split()) <= 25:
            out.append(part)
    return list(dict.fromkeys(out))


def source_domain(url):
    try:
        u = urlsplit(url or '')
        if u.scheme not in ('http','https'): return ''
        host = (u.hostname or '').lower().rstrip('.')
        parts = host.split('.')
        if len(parts)<2: return ''
        n = 3 if '.'.join(parts[-2:]) in {'com.vn','net.vn','org.vn','edu.vn','gov.vn','co.uk','com.au'} else 2
        return '.'.join(parts[-n:])
    except ValueError:
        return ''


def author_evidence(author, heading, snippet):
    if not author: return 0.0
    n = normalized(author)
    if not n: return 0.0
    content = normalized((heading or '')+' '+(snippet or ''))
    if f' {n} ' in f' {content} ': return 100.0
    words = content.split(); count = len(n.split())
    return max((title_similarity(n, ' '.join(words[i:i+k])) for k in range(max(1,count-1),count+2) for i in range(len(words)-k+1)), default=0.0)


def suggest_metadata(metadata, results):
    """Returns an evidence-backed suggestion, never a verified bibliographic record."""
    raw = metadata.get('title') or ''; author = metadata.get('author') or ''
    if not raw: return None
    groups = defaultdict(dict)
    for r in results:
        url = r.get('link') or ''; domain = source_domain(url)
        if not domain: continue
        heading = r.get('title') or ''; snippet = r.get('snippet') or ''
        a = author_evidence(author, heading, snippet)
        for candidate in title_parts(heading):
            t = title_similarity(raw, candidate)
            if t < 82: continue
            # One-word/short OCR titles are ambiguous, even if two sites agree.
            if len(normalized(raw).replace(' ','')) < 7 and a < 90: continue
            key = normalized(candidate)
            e = {'title': candidate, 'link': url, 'domain': domain, 'title_match': round(t,2), 'author_match': round(a,2)}
            old = groups[key].get(domain)
            if old is None or (t,a) > (old['title_match'],old['author_match']): groups[key][domain] = e
    ranked = []
    for key, sources in groups.items():
        evidence = list(sources.values())
        t = max(e['title_match'] for e in evidence); a = max(e['author_match'] for e in evidence)
        # Matching title across distinct domains is supporting, not independent proof.
        score = t + min(len(evidence)-1, 2)*5 + (a*.08 if author else 0)
        ranked.append((score, key, evidence, t, a))
    if not ranked: return None
    ranked.sort(key=lambda v:v[0], reverse=True)
    score,key,evidence,t,a = ranked[0]
    if len(ranked)>1 and score-ranked[1][0]<4: return None
    if author and a < 80: return None
    if len(evidence)<2 and (not author or a<90 or t<88): return None
    # Prefer a spelling with diacritics, retaining actual source wording.
    title = max(evidence, key=lambda e: sum(ord(c)>127 for c in e['title']))['title']
    return {'title':title,'author_ocr':author,'status':'multi_source_suggestion' if len(evidence)>=2 else 'single_source_suggestion','source_count':len(evidence),'title_match':t,'author_match':a,'sources':evidence}
