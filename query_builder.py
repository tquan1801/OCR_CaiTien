from keywords import strip_accents


def build_queries(metadata, keywords=()):
    t=(metadata.get('title') or '').replace('"','').strip()
    a=(metadata.get('author') or '').replace('"','').strip()
    isbn=metadata.get('isbn'); queries=[]
    if isbn: queries.append(f'"{isbn}" sách')
    # OCR titles may contain omissions; do not require an exact phrase.
    if t and a and not metadata.get('title_is_partial'): queries.append(f'"{t}" "{a}"')
    if t: queries.append(f'{t} {a} sách')
    if t and a: queries.append(f'{t} sách')
    if t: queries.append(f'{strip_accents(t)} {strip_accents(a)} sách')
    for c in metadata.get('candidates',[]):
        if c['title'] != t: queries.append(f"{c['title']} {a} sách")
    if keywords: queries.append(' '.join(keywords)+' sách')
    return list(dict.fromkeys(' '.join(q.split()) for q in queries if q.strip()))
