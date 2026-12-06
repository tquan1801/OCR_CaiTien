import re
from dataclasses import asdict
from functools import lru_cache
from layout_analyzer import read_lines, group_rows, linked_rows, row_box
from keywords import strip_accents, is_publisher_line, KNOWN_PUBLISHERS, tokenize_line, term_scores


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
    if re.search(r'\b(nguoi dich|dich gia|hieu dinh|minh hoa)\b|\bdich$',p): return 'TRANSLATOR',0
    if re.match(r'^tac gia\b',p): return 'AUTHOR',1
    if re.match(r'^(chu bien|bien soan)\b',p): return 'CONTRIBUTOR',0
    if not p or (len(p)<=3 and not any(c in 'aeiouy0123456789' for c in p)) or (len(flat)>15 and len(p.split())==1): return 'NOISE',0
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
        if not l.box or labels[l.index][0]!='CANDIDATE' or l.position>.30: continue
        # Restrict to short Latin names with original uppercase/title case and no digits.
        words=l.text.split()
        if not 2<=len(words)<=4 or not all(re.fullmatch(r"[A-Za-z]+(?:[-'][A-Za-z]+)?", w) and w[0].isupper() for w in words): continue
        if any(w.lower() in {'the','a','an','of','and','for','in','book','edition','new','york','times','best','seller','bestseller','by'} for w in words): continue
        x,y,r,z=l.box; h=z-y
        below=[q for q in prominent if q.box[1]>=z and q.size>=1.7*l.size and max(0,min(r,q.box[2])-max(x,q.box[0]))/min(r-x,q.box[2]-q.box[0])>=.5]
        # A credited translator directly below a short line strongly supports author role.
        translator=any(q.box and labels[q.index][0]=='TRANSLATOR' and 0<=q.box[1]-z<=1.5*h for q in lines)
        if below and translator:
            labels[l.index]=('AUTHOR_CANDIDATE',.82)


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

def extract_metadata(results, corpus=None, min_score=.6, image_size=None, use_ner=False):
    lines=read_lines(results,min_score,image_size)
    labels={l.index:classify(l,use_ner) for l in lines}
    review_blocks(lines, labels)
    foreign_author_candidates(lines, labels)
    usable=[l for l in lines if labels[l.index][0] in ('CANDIDATE','AUTHOR_CANDIDATE','AUTHOR')]
    scores=term_scores(' '.join(t for l in usable if labels[l.index][0]=='CANDIDATE' for t in tokenize_line(l.text)),corpus)
    max_tf=max(scores.values(),default=1) or 1
    groups=[]
    rows=group_rows([l for l in usable if labels[l.index][0]=='CANDIDATE'])
    if not rows:
        rows=group_rows([l for l in usable if labels[l.index][0]=='AUTHOR_CANDIDATE'])
    for i,row in enumerate(rows):
        group=[]; used_rows=[]
        for n in rows[i:i+5]:
            if used_rows and not linked_rows(used_rows[-1],n): break
            used_rows.append(n); group.extend(n)
            tokens=[t for q in group for t in tokenize_line(q.text)]
            tf=sum(scores.get(t,0)/max_tf for t in tokens)/max(1,len(tokens))
            size=sum(q.size for q in group)/len(group)
            conf=sum(q.confidence for q in group)/len(group)
            pos=sum(1-abs(q.position-.45) for q in group)/len(group)
            person=max(labels[q.index][1] for q in group)
            coherence=.35 if len(group)==1 else min(1,.58+.12*len(group))
            score=.43*size+.23*coherence+.10*tf+.08*pos+.08*conf+.08*min(1,len(group)/4)-.35*person
            groups.append({'title':' '.join(q.text for q in group),'score':round(max(0,score),4),'ids':[q.index for q in group]})
    # Bridge a smaller translated-title row instead of terminating at it.
    interleaved={}
    for i in range(len(rows)-2):
        pair=interleaved_rows(rows,i)
        if not pair: continue
        main,secondary=pair
        ids=[q.index for q in main]
        base=max((g['score'] for g in groups if set(g['ids']).issubset(ids)),default=0)
        groups.append({'title':' '.join(q.text for q in main),'score':round(min(1,base+.13),4),'ids':ids})
        # Keep the translated text separately, never append to the original title.
        following=rows[i+3] if i+3<len(rows) else []
        if following and row_box(following):
            A=row_box(rows[i+2]); B=row_box(following)
            h=max(q.box[3]-q.box[1] for q in rows[i+2]); H=max(q.box[3]-q.box[1] for q in following)
            overlap=max(0,min(A[2],B[2])-max(A[0],B[0]))/min(A[2]-A[0],B[2]-B[0])
            if H<=.55*h and -.55*h<=B[1]-A[3]<=.45*h and overlap>=.65:
                secondary=secondary+following
        interleaved[tuple(ids)]=secondary
    groups.sort(key=lambda g:g['score'],reverse=True)
    # Retain a person-like title as fallback if it is the only candidate.
    best=groups[0] if groups else {'title':'','score':0,'ids':[]}
    secondary=interleaved.get(tuple(best['ids']),[])
    for q in secondary: labels[q.index]=('SUBTITLE',0)
    authors=sorted([l for l in usable if labels[l.index][1]>=.75 and l.index not in best['ids'] and (l.size>=.18 or labels[l.index][1]>=.82 or labels[l.index][0]=='AUTHOR')],key=lambda l:(labels[l.index][1],l.confidence),reverse=True)
    author=re.sub(r'^tác giả\s*[:：-]?\s*','',authors[0].text,flags=re.I) if authors else ''
    if authors and strip_accents(author).startswith('tac gia '): author=' '.join(author.split()[2:]).lstrip(': -')
    diagnostics=[]
    for l in lines:
        label= 'TITLE' if l.index in best['ids'] else 'AUTHOR' if authors and l.index==authors[0].index else labels[l.index][0]
        diagnostics.append({**asdict(l),'label':label,'author_score':labels[l.index][1]})
    return {'title':best['title'],'author':author,'isbn':next((s for l in lines if (s:=detect_isbn(l.text))),None),'publisher':next((l.text for l in lines if labels[l.index][0]=='PUBLISHER'),''),'institution':next((l.text for l in lines if labels[l.index][0]=='INSTITUTION'),''),'audience':next((l.text for l in lines if labels[l.index][0]=='AUDIENCE'),''),'subtitle':' '.join(q.text for q in secondary),'title_score':best['score'],'title_is_partial':True,'candidates':groups[:5],'lines':diagnostics}


def metadata_keywords(metadata, corpus=None, k=3):
    """Rank terms only from selected title; keep author as an intact phrase."""
    title=metadata.get('title') or ''
    author=metadata.get('author') or ''
    doc=' '.join(tokenize_line(title))
    scores=term_scores(doc,corpus)
    terms=[t.replace('_',' ') for t in sorted(scores,key=scores.get,reverse=True)]
    if author: terms=[author]+terms
    return list(dict.fromkeys(terms))[:max(2,min(4,k))],doc
