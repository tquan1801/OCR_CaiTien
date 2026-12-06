import re
from dataclasses import asdict
from functools import lru_cache
from statistics import median
from layout_analyzer import read_lines, group_rows, linked_rows, row_box
from keywords import (strip_accents, is_publisher_line, KNOWN_PUBLISHERS,
                      tokenize_line, local_tfidf_scores, select_keyword_phrases)


def isbn_valid(s):
    if len(s)==13 and s.isdigit() and s.startswith(('978','979')):
        return sum(int(c)*(1 if i%2==0 else 3) for i,c in enumerate(s))%10==0
    if re.fullmatch(r'\d{9}[\dX]',s):
        return sum((10-i)*(10 if c=='X' else int(c)) for i,c in enumerate(s))%11==0
    return False


def detect_isbn(text):
    for m in re.finditer(r'(?<!\d)(?:\d[\s-]*){9,12}[\dXx](?!\d)',text):
        s=re.sub(r'[\s-]','',m.group()).upper()
        if isbn_valid(s): return s
    return None


@lru_cache(maxsize=2048)
def person_score(text, use_ner=False):
    words=strip_accents(text).split()
    if not 2<=len(words)<=6: return 0
    if use_ner:
        try:
            from underthesea import ner
            tags=ner(text.title() if text.isupper() else text)
            if tags:
                coverage=sum(len(str(t[0]).split()) for t in tags if str(t[-1]).endswith('-PER'))/max(1,len(text.split()))
                if coverage >= .75: return .95
        except Exception:
            pass
    words=strip_accents(text).split()
    surnames={'nguyen','tran','le','pham','hoang','huynh','phan','vu','vo','dang','bui','do','ngo','duong','ly','to','truong','dinh'}
    return .78 if 2<=len(words)<=5 and words[0] in surnames else 0


def classify(line, use_ner):
    p=strip_accents(line.text)
    flat=p.replace(' ','')
    if re.match(r'^bo giao d[a-z]* va dao t[a-z]*\b',p): return 'INSTITUTION',0
    if re.match(r'^\s*[（(]\s*',line.text) and re.match(r'^(danh cho|dung cho|danh rieng cho|for students)\b',p): return 'AUDIENCE',0
    if detect_isbn(line.text) or p.startswith('isbn '): return 'ISBN',0
    if is_publisher_line(p) or flat.startswith(('nhaxuatban','nxb')) or (p in KNOWN_PUBLISHERS and (line.size < .65 or line.position > .8)): return 'PUBLISHER',0
    if re.search(r'^(tai ban|in lan|lan in|[il]n l[a-z]{1,3} th[a-z]*)\b',p) or (line.size<.4 and re.search(r'\d',p) and re.search(r'^(in|ln|iln)\b',p)): return 'EDITION',0
    if (re.search(r'^(sach ban chay|best ?seller|giai thuong|binh chon|bia sach cua nam|hon \d+|new york times)\b',p)
        or flat.startswith(('dachuyen','dachuy','chuyenthe','dungthanh'))
        or (line.size<.55 and (p in ('ban','phim','truyen dai','truyn dai','tieu thuyet') or re.fullmatch(r'[\d\s]+',p) and len(p.replace(' ','') )>=5))): return 'PROMOTION',0
    # Quotes also occur in real short book titles; only treat prose-like quotes as reviews.
    if (line.text.lstrip().startswith(('"','“','«')) or line.text.rstrip().endswith(('"','”','»'))) and len(p.split()) >= 7 and line.box and line.size < .65: return 'REVIEW',0
    if re.search(r'\b(nguoi dich|dich gia|bien dich|hieu dinh|minh hoa)\b|\bdich$',p): return 'TRANSLATOR',0
    if p == 'tac gia': return 'PROMOTION',0
    if re.match(r'^tac gia\s+\w',p): return 'AUTHOR',1
    if re.match(r'^(chu bien|bien soan)\b',p): return 'CONTRIBUTOR',0
    # Collection/series captions alone are too ambiguous to name a book.
    # Keep them visible as uncertain labels, rather than silently treating them as titles.
    if (re.search(r'\b(collection|collections|series|imprint)\b', p)
            and 2 <= len(p.split()) <= 4 and line.text.isupper()):
        return 'SERIES_CANDIDATE',0
    if not p:
        return 'NOISE',0
    # OCR can lose all vowels in stylized title words. Retain the fragment until
    # geometry decides whether it belongs to a coherent title block.
    if len(flat) <= 3 and not any(c in 'aeiouy0123456789' for c in flat):
        return 'FRAGMENT_CANDIDATE',0
    if len(flat) > 40 and len(p.split()) == 1:
        return 'NOISE',0
    a=person_score(line.text,use_ner)
    return ('AUTHOR_CANDIDATE' if a>=.75 else 'CANDIDATE'),a


def review_blocks(lines, labels):
    """Propagate a review label only to adjacent prose of comparable typography.
    Use OCR geometry, not OCR spelling; no extra model or network requests.
    """
    def prose(l):
        return len(strip_accents(l.text).split()) >= 7

    def near(a,b):
        if not a.box or not b.box: return False
        x,y,r,z=a.box; X,Y,R,Z=b.box
        h,H=z-y,Z-Y
        overlap=max(0,min(r,R)-max(x,X))/min(r-x,R-X)
        dy=(Y+Z-y-z)/2
        return (min(h,H)/max(h,H)>=.65 and 0<dy<=1.65*max(h,H)
                and Y-z<=.65*max(h,H) and overlap>=.45)

    # A small, long review sentence may have lost both quote marks. Require
    # multiple signals: typography, prose length, and a review cue or punctuation.
    prominent=max((l.size for l in lines if labels[l.index][0]=='CANDIDATE'
                   and len(strip_accents(l.text).split())<=6 and l.box),default=0)
    for l in lines:
        if labels[l.index][0]!='CANDIDATE' or not prominent or not l.box: continue
        plain=strip_accents(l.text)
        words=plain.split()
        cue=re.search(r'\b(tac ph[a-z]*m|cam xuc|mieu ta|noi buon|doc gia|cuon sach|mot cau chuyen|day la|a novel|a story)\b',plain)
        if len(words)>=9 and l.size<=.60*prominent and (cue or l.text.rstrip().endswith(('.', '!', '?'))):
            labels[l.index]=('REVIEW',0)
    # A review can span lines; extend in both directions without jumping to title-size text.
    for seq in (lines, list(reversed(lines))):
        previous=None
        for l in seq:
            if labels[l.index][0]=='REVIEW':
                previous=l; continue
            if previous and labels[l.index][0]=='CANDIDATE' and prose(l):
                a,b=(previous,l) if previous.box and l.box and previous.box[1]<=l.box[1] else (l,previous)
                if near(a,b):
                    labels[l.index]=('REVIEW',0); previous=l; continue
            previous=None



def foreign_author_candidates(lines, labels):
    """Conservative layout-based fallback; not a name dictionary or NER."""
    prominent=[l for l in lines if l.box and labels[l.index][0]=='CANDIDATE' and l.size>=.65]
    for l in lines:
        if not l.box or labels[l.index][0]!='CANDIDATE' or l.position>.65: continue
        # Restrict to short Latin names with original uppercase/title case and no digits.
        words=l.text.split()
        if not 2<=len(words)<=4 or not all(re.fullmatch(r"[A-Za-z]+(?:[-'][A-Za-z]+)?", w) and w[0].isupper() for w in words): continue
        if any(w.lower() in {'the','a','an','of','and','for','in','book','edition','new','york','times','best','seller','bestseller','by'} for w in words): continue
        x,y,r,z=l.box; h=z-y
        below=[q for q in prominent if q.box[1]>=z and q.size>=1.7*l.size and max(0,min(r,q.box[2])-max(x,q.box[0]))/min(r-x,q.box[2]-q.box[0])>=.5]
        translator=any(q.box and labels[q.index][0]=='TRANSLATOR' and 0<=q.box[1]-z<=1.5*h for q in lines)
        if below and translator and l.position<=.30:
            labels[l.index]=('AUTHOR_CANDIDATE',.82)
            continue
        # A separate name-like heading just above a much larger title,
        # with a translator credit along that title's lower edge.
        for t in prominent:
            X,Y,R,Z=t.box; H=Z-Y
            overlap=max(0,min(r,R)-max(x,X))/min(r-x,R-X)
            if H<2.5*h or not (-.35*h<=Y-z<=1.5*h) or overlap<.65: continue
            if any(q.box and labels[q.index][0]=='TRANSLATOR' and Z-.35*H<=q.box[1]<=Z+.25*H and X<=q.box[0]<R for q in lines):
                labels[l.index]=('AUTHOR_CANDIDATE',.82)
                break


def interleaved_rows(rows, i):
    """Find two prominent aligned rows separated by a smaller text layer."""
    if i+2>=len(rows): return None
    a,b,c=rows[i:i+3]; A,B,C=map(row_box,(a,b,c))
    if not all((A,B,C)): return None
    h,H,K=(max(q.box[3]-q.box[1] for q in row) for row in (a,b,c))
    if not (H<=.55*min(h,K) and min(h,K)>=.55*max(h,K)): return None
    # Same wide, aligned typography; smaller row centred between the two.
    overlap=max(0,min(A[2],C[2])-max(A[0],C[0]))/min(A[2]-A[0],C[2]-C[0])
    inside=max(0,min(A[2],C[2],B[2])-max(A[0],C[0],B[0]))/(B[2]-B[0])
    dy=(C[1]+C[3]-A[1]-A[3])/2
    if overlap<.65 or inside<.65 or dy>2.0*max(h,K) or not linked_rows(a,c): return None
    # Prefer original-language Latin rows when the intervening row uses diacritics.
    main=' '.join(q.text for q in a+c)
    middle=' '.join(q.text for q in b)
    if not all(ord(ch)<128 for ch in main) or not any(ord(ch)>127 and ch.isalpha() for ch in middle): return None
    return a+c, b


def split_camel_heading(text):
    """Split visible case boundaries only; never guess missing spaces in ALLCAPS."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)


def compact_heading_candidates(lines, labels):
    """Find uncertain isolated headings above a coherent multi-line title.

    A compact name is not asserted to be a person. It is supporting text and
    raises a review flag. No dictionary of author/book names is consulted.
    """
    evidence = {}
    accepted = {'CANDIDATE', 'FRAGMENT_CANDIDATE'}
    for heading in lines:
        if labels[heading.index][0] != 'CANDIDATE' or not heading.box:
            continue
        text = heading.text.strip()
        if len(text.replace(' ', '')) < 7 or not text.replace(' ', '').isalpha() or len(text.split()) > 4:
            continue
        split = split_camel_heading(text)
        camel = split != text and 2 <= len(split.split()) <= 4
        if not (camel or text.isupper()):
            continue
        hx, hy, hr, hz = heading.box
        hh = hz-hy
        lower = [line for line in lines if line.box
                 and labels[line.index][0] in accepted
                 and line.index != heading.index and line.box[1] >= hz]
        rows = group_rows(lower)
        if not rows:
            continue
        # The candidate must head the first nearby connected block, not any
        # unrelated paragraph elsewhere on the cover.
        chain = [rows[0]]
        for row in rows[1:6]:
            if not linked_rows(chain[-1], row):
                break
            chain.append(row)
        if len(chain) < 3:
            continue
        block = [line for row in chain for line in row]
        meaningful = sum(labels[line.index][0] == 'CANDIDATE' for line in block)
        if meaningful < 2:
            continue
        heights = [line.box[3]-line.box[1] for line in block]
        mh = median(heights)
        bounds = row_box(block)
        bx, by, br, bz = bounds
        overlap = max(0, min(hr,br)-max(hx,bx))/min(hr-hx,br-bx)
        if overlap < .45 or by-hz > 1.5*max(hh,mh):
            continue
        # A giant all-caps line is a separate typography layer. CamelCase
        # names may instead be much smaller than the title below.
        if text.isupper() and hh < 1.7*mh:
            continue
        if camel and hh > .80*mh:
            continue
        labels[heading.index] = ('AUTHOR_SUPPORT', .64)
        evidence[heading.index] = {
            'text': split,
            'reason': 'camelcase_heading' if camel else 'compact_heading',
            'raw': text,
        }
    return evidence


def split_author_heading(lines, labels):
    """Two name-like rows immediately followed by a translator credit.

    Evidence is positional, not a verified person identity. Require a separate
    lower text block; avoid combining unrelated single-word title rows.
    """
    evidence = {}
    for i in range(len(lines)-3):
        a,b,c = lines[i:i+3]
        if not all(q.box for q in (a,b,c)):
            continue
        if any(labels[q.index][0] != 'CANDIDATE' for q in (a,b)) or labels[c.index][0] != 'TRANSLATOR':
            continue
        if not all(re.fullmatch(r"[A-Z][a-z]{2,24}", q.text) for q in (a,b)):
            continue
        if not linked_rows([a],[b]):
            continue
        h=max(a.box[3]-a.box[1], b.box[3]-b.box[1])
        if not (-.3*h <= c.box[1]-b.box[3] <= 1.5*h):
            continue
        if max(0,min(b.box[2],c.box[2])-max(b.box[0],c.box[0])) < .4*min(b.box[2]-b.box[0],c.box[2]-c.box[0]):
            continue
        lower=[q for q in lines[i+3:] if q.box and labels[q.index][0]=='CANDIDATE' and q.box[1]>c.box[3]+h]
        if len(lower)<2:
            continue
        labels[a.index]=labels[b.index]=('AUTHOR_SUPPORT',.64)
        evidence[a.index]={'text':a.text+' '+b.text,'raw':a.text+' '+b.text,'reason':'split_name_with_translator'}
    return evidence


def _stacked_link(a,b,used_rows):
    """Allow a slightly larger gap in an established narrow vertical title."""
    if len(used_rows)<2 or not all(len(row)==1 for row in (*used_rows,a,b)):
        return False
    A,B=row_box(a),row_box(b)
    if not A or not B: return False
    x,y,r,z=A; X,Y,R,Z=B
    h,H=z-y,Z-Y
    if any(len(q.text.split())>3 for row in (*used_rows,b) for q in row): return False
    overlap=max(0,min(r,R)-max(x,X))/min(r-x,R-X)
    return min(h,H)>=.60*max(h,H) and .0<=Y-z<=1.35*max(h,H) and overlap>=.50


def _continuation_link(a,b):
    A,B=row_box(a),row_box(b)
    if not A or not B: return False
    x,y,r,z=A; X,Y,R,Z=B; h=z-y; H=Z-Y
    plain=strip_accents(' '.join(q.text for q in b))
    if not re.match(r'^(cua|va|trong|tren|duoi|voi|qua|o)\s+\w',plain): return False
    overlap=max(0,min(r,R)-max(x,X))/min(r-x,R-X)
    return .20<=H/h<=1.15 and -.25*h<=Y-z<=.30*h and overlap>=.65 and R-X>=.30*(r-x)


def _blocked_link(a, b, lines, labels, allow_translator=False):
    """Do not bridge across an excluded credit, review or branding row."""
    A, B = row_box(a), row_box(b)
    if not A or not B:
        return False
    low = (A[1]+A[3])/2
    high = (B[1]+B[3])/2
    allowed = {'CANDIDATE', 'FRAGMENT_CANDIDATE'}
    for line in lines:
        if not line.box or labels[line.index][0] in allowed or (allow_translator and labels[line.index][0]=='TRANSLATOR'):
            continue
        x,y,r,z = line.box
        cy = (y+z)/2
        if low < cy < high:
            span = (min(A[0],B[0]), max(A[2],B[2]))
            if max(0,min(r,span[1])-max(x,span[0]))/min(r-x,span[1]-span[0]) >= .35:
                return True
    return False

def extract_metadata(results, min_score=.6, image_size=None, use_ner=False):
    """Choose metadata with layout evidence; no persistent/user corpus is used."""
    lines = read_lines(results, min_score, image_size)
    labels = {line.index: classify(line, use_ner) for line in lines}
    review_blocks(lines, labels)
    foreign_author_candidates(lines, labels)
    heading_evidence = split_author_heading(lines, labels)
    heading_evidence.update(compact_heading_candidates(lines, labels))
    usable = [line for line in lines if labels[line.index][0] in
              ('CANDIDATE', 'FRAGMENT_CANDIDATE', 'AUTHOR_CANDIDATE', 'AUTHOR')]
    eligible = [line for line in usable if labels[line.index][0] in
                ('CANDIDATE', 'FRAGMENT_CANDIDATE')]
    scores = local_tfidf_scores([line.text for line in eligible])
    max_tf = max(scores.values(), default=1) or 1
    # Author typography must not shrink the salience of every title line.
    size_reference = max((line.size for line in eligible), default=1) or 1
    rows = group_rows(eligible)
    if not rows:
        rows = group_rows([line for line in usable if labels[line.index][0] == 'AUTHOR_CANDIDATE'])
    groups = []
    for i in range(len(rows)):
        group = []
        used_rows = []
        for row in rows[i:i+8]:
            if used_rows:
                continuation = _continuation_link(used_rows[-1],row)
                if (not (linked_rows(used_rows[-1],row) or _stacked_link(used_rows[-1],row,used_rows) or continuation)
                    or _blocked_link(used_rows[-1],row,lines,labels,allow_translator=continuation)):
                    break
            used_rows.append(row)
            group.extend(row)
            # Consonant-only fragments need other readable lines as anchors.
            if all(labels[line.index][0] == 'FRAGMENT_CANDIDATE' for line in group):
                continue
            if len(group) == 1 and labels[group[0].index][0] == 'FRAGMENT_CANDIDATE':
                continue
            tokens = [token for line in group for token in tokenize_line(line.text)]
            tf = sum(scores.get(token,0)/max_tf for token in tokens)/max(1,len(tokens))
            size = sum(min(1,line.size/size_reference) for line in group)/len(group)
            confidence = sum(line.confidence for line in group)/len(group)
            position = sum(1-abs(line.position-.45) for line in group)/len(group)
            person = max(labels[line.index][1] for line in group)
            coherence = .35 if len(group)==1 else min(1,.58+.12*len(group))
            score = (.43*size + .23*coherence + .10*tf + .08*position
                     + .08*confidence + .08*min(1,len(group)/4) - .35*person)
            if len(used_rows)>1 and _continuation_link(used_rows[-2],row):
                score += .20
            groups.append({'title':' '.join(line.text for line in group),
                           'score':round(max(0,score),4),
                           'ids':[line.index for line in group]})
    # Preserve the existing two-layer bilingual-title layout support.
    interleaved = {}
    for i in range(len(rows)-2):
        pair = interleaved_rows(rows,i)
        if not pair:
            continue
        main, secondary = pair
        ids = [line.index for line in main]
        base = max((g['score'] for g in groups if set(g['ids']).issubset(ids)),default=0)
        groups.append({'title':' '.join(line.text for line in main),
                       'score':round(min(1,base+.13),4),'ids':ids})
        following = rows[i+3] if i+3<len(rows) else []
        if following and row_box(following):
            A, B = row_box(rows[i+2]), row_box(following)
            h = max(line.box[3]-line.box[1] for line in rows[i+2])
            H = max(line.box[3]-line.box[1] for line in following)
            overlap = max(0,min(A[2],B[2])-max(A[0],B[0]))/min(A[2]-A[0],B[2]-B[0])
            if H<=.55*h and -.55*h<=B[1]-A[3]<=.45*h and overlap>=.65:
                secondary += following
        interleaved[tuple(ids)] = secondary
    # A strict subset is not a complete title when its compatible full block
    # has essentially equal support. This prevents dropping short first/last words.
    original_scores = {tuple(group['ids']): group['score'] for group in groups}
    for group in groups:
        contained = [other for other in groups
                     if set(group['ids']) < set(other['ids'])
                     and original_scores[tuple(other['ids'])] >= original_scores[tuple(group['ids'])]-.06]
        if contained:
            group['score'] = round(max(0, group['score']-.055),4)
    groups.sort(key=lambda group: group['score'], reverse=True)
    best = groups[0] if groups else {'title':'','score':0,'ids':[]}
    selected = [next(line for line in lines if line.index==idx) for idx in best['ids']]
    secondary = interleaved.get(tuple(best['ids']),[])
    for line in secondary:
        labels[line.index] = ('SUBTITLE',0)
    authors = sorted([line for line in usable
                      if labels[line.index][1]>=.75 and line.index not in best['ids']
                      and (line.size>=.18 or labels[line.index][1]>=.82
                           or labels[line.index][0]=='AUTHOR')],
                     key=lambda line:(labels[line.index][1],line.confidence),reverse=True)
    author = re.sub(r'^tác giả\s*[:：-]?\s*','',authors[0].text,flags=re.I) if authors else ''
    if authors and strip_accents(author).startswith('tac gia '):
        author = ' '.join(author.split()[2:]).lstrip(': -')
    supporting = next(iter(heading_evidence.values()), None)
    author_candidate = supporting['text'] if supporting and not author else ''
    author_evidence = supporting['reason'] if author_candidate else ('layout_name' if authors and labels[authors[0].index][1]==.82 else '')
    isbn = next((value for line in lines if (value:=detect_isbn(line.text))),None)
    fragments = [line.text for line in selected]
    weak_fragments = [line.text for line in selected if labels[line.index][0]=='FRAGMENT_CANDIDATE']
    warnings = []
    if author_candidate:
        warnings.append('Dòng chữ phía trên có thể là tên tác giả; chưa đủ căn cứ xác nhận.')
    if weak_fragments:
        warnings.append('Tên sách chứa mảnh chữ OCR chưa rõ. Hệ thống giữ nguyên chữ đã đọc, không tự sửa chính tả.')
    if not best['title'] and not isbn:
        status = 'insufficient'
        if any(label[0]=='SERIES_CANDIDATE' for label in labels.values()):
            warnings.append('Chỉ nhận diện được dòng có thể là tên bộ sưu tập. Hãy kiểm tra ảnh bìa hoặc nhập tên sách.')
        else:
            warnings.append('Chưa đủ dữ liệu để xác định tên sách. Hãy dùng ảnh rõ hơn hoặc nhập tên sách.')
    else:
        status = 'needs_review' if warnings else 'candidate'
    diagnostics = []
    for line in lines:
        role = ('TITLE' if line.index in best['ids'] else
                'AUTHOR' if authors and line.index==authors[0].index else labels[line.index][0])
        diagnostics.append({**asdict(line),'label':role,'author_score':labels[line.index][1]})
    # Keep alternative compact headings visible for inspection without using
    # them as the selected title or claiming they are confirmed names.
    alternatives = groups[:5]
    for idx, evidence in heading_evidence.items():
        if len(alternatives)<5:
            alternatives.append({'title':evidence['raw'],'score':0,'ids':[idx],
                                 'role':'uncertain_heading'})
    return {
        'title':best['title'], 'title_fragments':fragments, 'author':author,
        'author_candidate':author_candidate, 'author_evidence':author_evidence,
        'isbn':isbn,
        'publisher':next((line.text for line in lines if labels[line.index][0]=='PUBLISHER'),''),
        'institution':next((line.text for line in lines if labels[line.index][0]=='INSTITUTION'),''),
        'audience':next((line.text for line in lines if labels[line.index][0]=='AUDIENCE'),''),
        'subtitle':' '.join(line.text for line in secondary),
        'title_score':best['score'], 'title_is_partial':True,
        'candidates':alternatives, 'lines':diagnostics,
        'status':status, 'warnings':warnings,
        'can_search':bool(best['title'] or isbn),
    }


def metadata_keywords(metadata):
    """Automatically select phrases; no corpus or user-selected top-k."""
    return select_keyword_phrases(metadata)
