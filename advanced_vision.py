"""Optional CPU vision enhancements. No network calls, patient data persistence or identity claims."""
import importlib.util, json, os, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image

def available(name):
    try:return importlib.util.find_spec(name) is not None
    except (ImportError,ValueError):return False

def capabilities():
    return {'opencv':available('cv2'),'neural':available('rapidocr_onnxruntime') and available('onnxruntime'),'zxing':available('zxingcpp')}

def views(im):
    """Candidate-only preprocessing; preserve original. Never warp unless a large convex label is found."""
    if not available('cv2'):return
    import cv2, numpy as np
    rgb=np.array(im.convert('RGB')); h,w=rgb.shape[:2]; gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    smooth=cv2.bilateralFilter(gray,7,35,35)
    clahe=cv2.createCLAHE(clipLimit=2.0,tileGridSize=(12,12)).apply(smooth)
    yield 'cv contrast',Image.fromarray(clahe),11
    # Suppress fine foil pattern; red printing is contrasted against neutral metal.
    r,g,b=cv2.split(rgb); red=np.clip(255-4*np.maximum(r.astype(np.int16)-np.maximum(g,b).astype(np.int16)-18,0),0,255).astype('uint8')
    for angle in (0,90,270):
        yield f'cv red {angle}',Image.fromarray(red).rotate(angle,expand=True),11
    mask=cv2.Canny(cv2.GaussianBlur(gray,(5,5),0),35,110)
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))
    contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    for c in sorted(contours,key=cv2.contourArea,reverse=True)[:8]:
        if cv2.contourArea(c)<.22*w*h:continue
        p=cv2.approxPolyDP(c,.025*cv2.arcLength(c,True),True)
        if len(p)!=4 or not cv2.isContourConvex(p):continue
        a=p.reshape(4,2).astype('float32'); s=a.sum(axis=1); d=np.diff(a,axis=1).ravel(); q=np.array([a[s.argmin()],a[d.argmin()],a[s.argmax()],a[d.argmax()]],np.float32)
        if len(np.unique(q,axis=0))!=4:continue
        tl,tr,br,bl=q; W=int(max(np.linalg.norm(tr-tl),np.linalg.norm(br-bl))); H=int(max(np.linalg.norm(bl-tl),np.linalg.norm(br-tr)))
        if min(W,H)<300 or max(W,H)>3000:continue
        dst=np.array([[0,0],[W-1,0],[W-1,H-1],[0,H-1]],np.float32)
        warped=cv2.warpPerspective(rgb,cv2.getPerspectiveTransform(q,dst),(W,H))
        yield 'cv perspective',Image.fromarray(warped),11
        break

def codes(im):
    """Read machine codes, not follow URLs. Return unverified payloads only."""
    found={}
    def add(kind,text):
        if isinstance(text,str) and 0<len(text)<=512 and len(found)<12:found[(str(kind),text)]={'format':str(kind),'text':text}
    if available('zxingcpp'):
        try:
            import zxingcpp
            for item in zxingcpp.read_barcodes(im.convert('RGB')):
                add(item.format,item.text)
        except Exception:pass
    if available('cv2') and not found:
        try:
            import cv2,numpy as np
            gray=cv2.cvtColor(np.array(im.convert('RGB')),cv2.COLOR_RGB2GRAY)
            detector=cv2.QRCodeDetector()
            text,_,_=detector.detectAndDecode(gray);add('QR',text)
            if not found:
                h,w=gray.shape
                for y in (0,.4):
                    for x in (0,.4):
                        crop=gray[int(y*h):int((y+.6)*h),int(x*w):int((x+.6)*w)]
                        text,_,_=detector.detectAndDecode(crop);add('QR',text)
        except Exception:pass
    return list(found.values())

def neural_read(im,timeout=18):
    """Run in a killable subprocess: bounded runtime, no model downloads at scan time.
    RapidOCR 1.4.4 includes local PP-OCR ONNX models. The worker returns recognized lines only.
    """
    if not capabilities()['neural']:return None,'Neural OCR not installed; using Tesseract.'
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'label.png'; im.save(path)
            p=subprocess.run([sys.executable,str(Path(__file__).resolve()),str(path)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=max(1,timeout),env={**os.environ,'OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2'})
            if p.returncode!=0:return None,'Neural OCR could not run; Tesseract fallback used.'
            result=json.loads(p.stdout.splitlines()[-1]); lines=result['lines']; scores=result['scores']
            if not lines:return None,'Neural OCR found no readable lines; Tesseract fallback used.'
            return ('\n'.join(lines)[:12000],round(sum(scores)/len(scores)*100) if scores else None),'Neural OCR reading included; verify disagreements.'
    except (OSError,subprocess.TimeoutExpired,ValueError,KeyError,IndexError):return None,'Neural OCR unavailable or timed out; Tesseract fallback used.'

if __name__=='__main__':
    from rapidocr_onnxruntime import RapidOCR
    import numpy as np
    engine=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=2)
    im=Image.open(sys.argv[1]).convert('RGB'); im.thumbnail((2200,2200))
    result,_=engine(np.asarray(im)[:,:,::-1].copy(),use_det=True,use_cls=True,use_rec=True)
    rows=[(str(item[1])[:500],float(item[2])) for item in (result or []) if len(item)>=3 and str(item[1]).strip() and 0<=float(item[2])<=1][:150]
    print(json.dumps({'lines':[x[0] for x in rows],'scores':[x[1] for x in rows]},ensure_ascii=True))
