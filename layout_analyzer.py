from dataclasses import dataclass

@dataclass
class Line:
    text: str
    confidence: float
    box: tuple | None
    index: int
    size: float = 1.0
    position: float = 0.5


def read_lines(results, min_score=.6, image_size=None):
    lines = []
    for r in results:
        boxes = r.get('rec_boxes')
        for i, (text, score) in enumerate(zip(r.get('rec_texts', []), r.get('rec_scores', []))):
            if float(score) < min_score or not str(text).strip():
                continue
            box = tuple(map(float, boxes[i])) if boxes is not None and i < len(boxes) else None
            if box and (len(box) != 4 or box[2] <= box[0] or box[3] <= box[1]):
                box = None
            lines.append(Line(str(text).strip(), float(score), box, len(lines)))
    heights = [l.box[3]-l.box[1] for l in lines if l.box]
    max_h = max(heights, default=1)
    bottom = image_size[1] if image_size else max((l.box[3] for l in lines if l.box), default=1)
    for l in lines:
        if l.box:
            l.size = (l.box[3]-l.box[1])/max_h
            l.position = min(1, max(0, (l.box[1]+l.box[3])/2/max(1,bottom)))
        else:
            l.size = .5
    return sorted(lines, key=lambda l: (l.box[1], l.box[0]) if l.box else (float('inf'), l.index))


def adjacent(a,b):
    if not a.box or not b.box:
        return False
    x,y,r,z = a.box
    X,Y,R,Z = b.box
    h,H = z-y,Z-Y
    overlap = max(0,min(r,R)-max(x,X))/min(r-x,R-X)
    horizontal = abs((y+z-Y-Z)/2) <= .35*max(h,H) and -0.2*max(h,H) <= X-r <= .8*max(h,H)
    vertical = -.25*max(h,H) <= Y-z <= .85*max(h,H) and overlap >= .35
    return min(h,H)/max(h,H) >= .45 and (horizontal or vertical)


def group_rows(lines):
    """Physical rows ordered by centre Y, fragments ordered left to right."""
    rows=[]
    for l in sorted(lines,key=lambda q: ((q.box[1]+q.box[3])/2,q.box[0]) if q.box else (float('inf'),q.index)):
        if not l.box:
            rows.append([l]); continue
        x,y,r,z=l.box; h=z-y; cy=(y+z)/2
        possible=[]
        for row in rows:
            if not row[0].box: continue
            anchor=max(row,key=lambda q:q.box[3]-q.box[1]); a,b,c,d=anchor.box; H=d-b
            dy=abs(cy-(b+d)/2)
            gap=min(max(0,q.box[0]-r,x-q.box[2]) for q in row)
            if dy<=.42*max(h,H) and min(h,H)>=.45*max(h,H) and gap<=1.15*max(h,H): possible.append((dy,row))
        if possible: min(possible,key=lambda p:p[0])[1].append(l)
        else: rows.append([l])
    for row in rows:
        row.sort(key=lambda l:l.box[0] if l.box else l.index)
    return rows


def row_box(row):
    if not all(q.box for q in row): return None
    return (min(q.box[0] for q in row),min(q.box[1] for q in row),max(q.box[2] for q in row),max(q.box[3] for q in row))


def linked_rows(a,b):
    A,B=row_box(a),row_box(b)
    if not A or not B:return False
    x,y,r,z=A; X,Y,R,Z=B
    h=max(q.box[3]-q.box[1] for q in a); H=max(q.box[3]-q.box[1] for q in b)
    overlap=max(0,min(r,R)-max(x,X))/min(r-x,R-X)
    dy=(Y+Z-y-z)/2
    return (.55<=min(h,H)/max(h,H) and .35*min(h,H)<=dy<=1.7*max(h,H) and -.55*max(h,H)<=Y-z<=.85*max(h,H) and overlap>=.30)
