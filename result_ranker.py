from rapidfuzz import fuzz
from keywords import strip_accents
from metadata_verifier import title_parts, title_similarity


def similarity(needle,haystack):
    import re
    n,h=(' '.join(strip_accents(re.sub(r'[^\w\s]', ' ', v)).split()) for v in (needle,haystack))
    if not n or not h: return 0
    if f' {n} ' in f' {h} ': return 100
    # Short titles must not match arbitrary substrings.
    if len(n.split())==1: return 0
    coverage=sum(w in h.split() for w in n.split())/len(n.split())
    return min(fuzz.partial_ratio(n,h), 100*max(coverage,.55))


def rank_results(results, metadata):
    ranked=[]
    title=metadata.get('title') or ''; author=metadata.get('author') or ''; isbn=metadata.get('isbn')
    for r in results:
        heading=r.get('title') or ''; content=heading+' '+(r.get('snippet') or '')
        t=max(similarity(title,heading),.85*similarity(title,content))
        # Missing OCR words should not prevent a longer web title from ranking.
        # This is supporting evidence, not a verified title correction.
        if metadata.get('title_is_partial') and len(title.split())>=3:
            tokens=strip_accents(title).split()
            hay=strip_accents(heading).split()
            from rapidfuzz.fuzz import ratio
            coverage=sum(any(ratio(word,w)>=75 for w in hay) for word in tokens)/len(tokens)
            t=max(t, 92*coverage)
        # Whole-candidate compact similarity handles OCR lost spaces/letters.
        compact=max((title_similarity(title,c) for c in title_parts(heading)), default=0)
        if compact>=82: t=max(t,compact)
        a=similarity(author,content)
        import re
        exact=bool(isbn and re.search(r'(?<!\d)'+r'[\s-]*'.join(map(re.escape,isbn))+r'(?!\d)',content,re.I))
        score=100 if exact else (.75*t+.25*a if author else .85*t)
        verified=exact or bool(author and similarity(title,heading)>=85 and a>=80 and (not metadata.get("title_is_partial") or (similarity(title,heading)==100 and len(title.split())>=3)))
        ranked.append({**r,'match_score':round(score,2),'title_match':round(t,2),'author_match':round(a,2),'strong_match':verified})
    return sorted(ranked,key=lambda r:(r['strong_match'],r['match_score']),reverse=True)
