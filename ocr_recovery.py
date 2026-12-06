"""Multiple OCR views, merged in original-image coordinates."""
import cv2
import numpy as np
from keywords import strip_accents


def _view(img, gray=False, limit=1400):
    h,w=img.shape[:2]
    scale=min(1.0,limit/max(h,w))
    resized=img if scale==1 else cv2.resize(img,(max(1,round(w*scale)),max(1,round(h*scale))),interpolation=cv2.INTER_CUBIC if scale>1 else cv2.INTER_AREA)
    if gray:
        resized=cv2.createCLAHE(clipLimit=2.0,tileGridSize=(8,8)).apply(cv2.cvtColor(resized,cv2.COLOR_BGR2GRAY))
        resized=cv2.cvtColor(resized,cv2.COLOR_GRAY2BGR)
    return resized


def _overlap(a,b):
    ix=max(0,min(a[2],b[2])-max(a[0],b[0])); iy=max(0,min(a[3],b[3])-max(a[1],b[1]))
    return ix*iy/max(1,min((a[2]-a[0])*(a[3]-a[1]),(b[2]-b[0])*(b[3]-b[1])))


def merge_detections(detections):
    # Suppress alternative readings of the same region, not neighboring words.
    def quality(d):
        t=d['text']; p=strip_accents(t); n=len(p.replace(' ',''))
        return d['score'] + .035*min(5,len(p.split())) + .001*min(45,n)
    kept=[]
    for d in sorted(detections,key=quality,reverse=True):
        if any(_overlap(d['box'],k['box'])>=.75 and (
            abs((d['box'][1]+d['box'][3]-k['box'][1]-k['box'][3])/2) <= .32*max(d['box'][3]-d['box'][1],k['box'][3]-k['box'][1])
            ) for k in kept): continue
        kept.append(d)
    return sorted(kept,key=lambda d:(d['box'][1],d['box'][0]))


def _pack(found):
    merged=merge_detections(found)
    return [{'rec_texts':[d['text'] for d in merged],
             'rec_scores':[d['score'] for d in merged],
             'rec_boxes':[d['box'] for d in merged]}]


def recognize_cover(ocr,image_path,recovery=False,min_score=.6,limit=1400,
                    stats=None):
    """Fast: one color pass. Recovery: up to two extra targeted passes.
    Coordinates always refer to the original image. No search calls here.
    """
    from time import perf_counter
    started=perf_counter()
    img=cv2.imdecode(np.fromfile(str(image_path),dtype=np.uint8),cv2.IMREAD_COLOR)
    if img is None: raise ValueError('Cannot read image: '+str(image_path))
    h,w=img.shape[:2]
    found=[]; warnings=[]; passes=[]; successes=0

    def run(x,y,r,z,gray,name,max_side):
        nonlocal successes
        crop=img[y:z,x:r]
        if crop.size==0: return
        v=_view(crop,gray,max_side); sy=(z-y)/v.shape[0]; sx=(r-x)/v.shape[1]
        t0=perf_counter(); local=[]
        try:
            for result in ocr.predict(v):
                boxes=result.get('rec_boxes')
                if boxes is None: continue
                for text,s,b in zip(result.get('rec_texts',[]),result.get('rec_scores',[]),boxes):
                    if float(s)<min_score or not str(text).strip(): continue
                    l,t,rr,bb=map(float,b)
                    if (y>0 and t<3) or (z<h and bb>v.shape[0]-3): continue
                    box=[max(0,round(x+l*sx)),max(0,round(y+t*sy)),min(w,round(x+rr*sx)),min(h,round(y+bb*sy))]
                    if box[2]>box[0] and box[3]>box[1]: local.append({'text':str(text),'score':float(s),'box':box})
            found.extend(local); successes+=1
        except Exception as exc:
            warnings.append(f'{name}: {exc}')
        finally:
            passes.append({'view':name,'seconds':round(perf_counter()-t0,3),'size':[v.shape[1],v.shape[0]]})

    def assess():
        from metadata_extractor import extract_metadata
        return extract_metadata(_pack(found),min_score=min_score,image_size=(w,h),use_ner=False)

    def sufficient(m):
        return bool(m['isbn'] or (m['title'] and m['author'] and m['title_score']>=.65))

    run(0,0,w,h,False,'color',limit)
    if recovery:
        m=assess()
        if not sufficient(m):
            run(0,0,w,h,True,'clahe',min(1800,max(1400,limit)))
            m=assess()
            if not sufficient(m):
                # Recover a missing author near the top; otherwise inspect the title area.
                a,b=(0,.48) if m['title'] and not m['author'] else (.15,.90)
                run(0,round(h*a),w,round(h*b),False,'targeted_crop',min(1800,max(1400,limit)))
    if not successes: raise RuntimeError(warnings[0] if warnings else 'OCR failed')
    if stats is not None:
        stats.update({'passes':passes,'ocr_calls':len(passes),'seconds':round(perf_counter()-started,3)})
    return _pack(found),img,warnings


def draw_result(img,results):
    canvas=img.copy()
    for r in results:
        for x,y,rr,z in r.get('rec_boxes',[]):
            cv2.rectangle(canvas,(x,y),(rr,z),(0,200,0),max(2,img.shape[1]//400))
    return canvas


def encode_preview(img, results, limit=900):
    """Resize first, annotate in preview coordinates, encode once per analysis."""
    h,w=img.shape[:2]
    scale=min(1.0,limit/max(h,w))
    W,H=max(1,round(w*scale)),max(1,round(h*scale))
    canvas=cv2.resize(img,(W,H),interpolation=cv2.INTER_AREA) if scale<1 else img.copy()
    for result in results:
        for x,y,r,z in result.get('rec_boxes',[]):
            cv2.rectangle(canvas,(round(x*W/w),round(y*H/h)),(round(r*W/w),round(z*H/h)),(0,200,0),max(2,W//400))
    ok,encoded=cv2.imencode('.jpg',canvas,[cv2.IMWRITE_JPEG_QUALITY,85])
    if not ok: raise ValueError('Cannot encode OCR preview')
    return encoded.tobytes()
