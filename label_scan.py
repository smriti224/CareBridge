"""Bounded local label image processing. OCR is an aid, never an identification decision."""
import csv, base64, binascii, io, os, re, subprocess, tempfile, threading, time, unicodedata
from pathlib import Path
from PIL import Image, ImageOps, ImageFilter, ImageStat, ImageChops, UnidentifiedImageError
from datetime import date
import calendar
from difflib import SequenceMatcher
from concurrent.futures import ThreadPoolExecutor
import advanced_vision as av

LANGUAGES={'eng':'English','hin':'Hindi','kan':'Kannada','tam':'Tamil','tel':'Telugu','mar':'Marathi','ben':'Bengali','mal':'Malayalam','guj':'Gujarati','pan':'Punjabi','ori':'Odia','asm':'Assamese','urd':'Urdu'}
MAX_BYTES=6_000_000
MAX_PIXELS=20_000_000
SLOTS=threading.BoundedSemaphore(1)

def installed(cmd):
    if not cmd: return []
    try:
        p=subprocess.run([cmd,'--list-langs'],capture_output=True,encoding='utf-8',errors='replace',timeout=5)
        return [k for k in LANGUAGES if k in p.stdout.splitlines()] if p.returncode==0 else []
    except (OSError,subprocess.TimeoutExpired): return []

def decode(value):
    if not isinstance(value,str) or len(value)>8_000_100: raise ValueError('Invalid image or image too large')
    try: raw=base64.b64decode(value.split(',')[-1],validate=True)
    except (ValueError,binascii.Error): raise ValueError('Invalid image encoding') from None
    if not raw or len(raw)>MAX_BYTES: raise ValueError('Image exceeds 6 MB or is empty')
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.format not in ('JPEG','PNG','WEBP'): raise ValueError('Use PNG, JPEG or WebP')
            if source.width*source.height>MAX_PIXELS: raise ValueError('Image exceeds 20 megapixels; resize it first')
            if getattr(source,'n_frames',1)!=1: raise ValueError('Animated images are not supported')
            im=ImageOps.exif_transpose(source).convert('RGB')
    except (OSError,Image.DecompressionBombError,UnidentifiedImageError): raise ValueError('Invalid or unreadable image') from None
    if min(im.size)<100: raise ValueError('Image is too small; retake a clear label photo')
    return im,len(raw)

def prepare(im,enhance=True):
    """Quality heuristics, not a calibrated recognition confidence score."""
    small=ImageOps.contain(im,(900,900)); gray=ImageOps.grayscale(small)
    hist=gray.histogram(); total=gray.width*gray.height
    white=sum(hist[250:])/total; dark=sum(hist[:18])/total
    edges=gray.filter(ImageFilter.FIND_EDGES).crop((1,1,gray.width-1,gray.height-1))
    sharp=ImageStat.Stat(edges).stddev[0]; contrast=ImageStat.Stat(gray).stddev[0]
    warnings=[]
    if min(im.size)<500: warnings.append('Low resolution: move closer or retake the photo.')
    if sharp<9: warnings.append('Possible blur or very little printed detail: refocus and retake if needed.')
    if white>.20: warnings.append('Large very bright areas: possible glare or white background. Check that no letters are hidden.')
    if dark>.20: warnings.append('Large dark areas: possible shadows. Use even lighting.')
    if contrast<22: warnings.append('Low contrast: check the original text and retake if unreadable.')
    im=ImageOps.contain(im,(2400,2400))
    if enhance:
        im=ImageOps.autocontrast(ImageOps.grayscale(im),cutoff=0.5).filter(ImageFilter.UnsharpMask(radius=1.3,percent=125,threshold=3))
    return im,warnings

def normalize_digits(text):
    return ''.join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in text)

# Recognize common printed field labels; no translation of medicine names or instructions.
ALIASES={'BATCH':['बैच','ಬ್ಯಾಚ್','தொகுதி','బ్యాచ్','बॅच','ব্যাচ','ബാച്ച്','બેચ','ਬੈਚ','ବ୍ୟାଚ୍','বেচ','بیچ'], 'EXPIRY':['समाप्ति','ಅವಧಿ ಮುಕ್ತಾಯ','காலாவதி','గడువు','कालबाह्यता','মেয়াদ','കാലാവധി','સમાપ્તિ','ਮਿਆਦ','ମିଆଦ','ম্যাদ','میعاد'], 'mg':['मि.ग्रा.','मिलीग्राम','ಮಿಗ್ರಾಂ','மி.கி.','మి.గ్రా.','মি.গ্রা.','മി.ഗ്രാം','મિ.ગ્રા.']}
def parse_text(text):
    text=normalize_digits(text)
    for standard,aliases in ALIASES.items():
        for alias in sorted(aliases,key=len,reverse=True): text=text.replace(alias,standard)
    return text

# Parse only actual printed text. Tesseract TSV is not CSV: quote marks in OCR words
# are literal characters and must never consume following rows.
def parse_tsv(raw):
    lines={}; confidences=[]
    for line in raw.splitlines():
        row=line.split('\t',11)
        if len(row)!=12 or row[0]!='5': continue
        word=row[11].strip()
        if not word or '\t' in word: continue
        try: score=float(row[10])
        except ValueError: continue
        if not 0<=score<=100: continue
        lines.setdefault(tuple(row[1:5]),[]).append(word)
        confidences.append(score)
    return '\n'.join(' '.join(words) for words in lines.values())[:6000],round(sum(confidences)/len(confidences)) if confidences else None

MONTHS={m.upper():i for i,m in enumerate(calendar.month_abbr) if m}
MONTHS.update({m.upper():i for i,m in enumerate(calendar.month_name) if m})
FIELDS=('medicine','strength','batch','expiry')
# Require units in genuine text; accept a printed dot between number and unit,
# but not metadata, a serial number or a long OCR decimal artifact.
STRENGTH=re.compile(r'(?<![0-9.])(\d{1,5}(?:\.\d{1,3})?)[ .]*?(mg|mcg|g|ml|iu)\b',re.I)
EXP=re.compile(r'\b(?:EXPIRY|EXP(?:IRATION)?(?:\s*DATE)?|EXP(?=[A-Z]{3}\.))\s*[:. _-]*([0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{1,2}[/.-][0-9]{1,2}[/.-][0-9]{2,4}|[0-9]{1,2}[/.-][0-9]{2,4}|[A-Z]{3,9}[ ._/-]+(?:20\s*\d\s*\d|\d{2}))',re.I)
BATCH=re.compile(r'\b(?:BATCH(?:\s*NO)?|B\s*\.?\s*NO|LOT(?:\s*NO)?)\s*[:#.,-]*\s*([A-Z0-9][A-Z0-9-]{2,24})\b',re.I)
def expiry_value(raw):
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}',raw):return date.fromisoformat(raw).isoformat()
    m=re.fullmatch(r'([A-Z]{3,9})[ ._/-]+([0-9 ]+)',raw.upper())
    if m:
        month=MONTHS.get(m[1]);year=int(m[2].replace(' ',''));year=year+2000 if year<100 else year
        if not month:raise ValueError('Unknown month')
        return date(year,month,calendar.monthrange(year,month)[1]).isoformat()
    parts=list(map(int,re.split(r'[/.-]',raw)))
    if len(parts)==2:
        month,year=parts;year=year+2000 if year<100 else year
        return date(year,month,calendar.monthrange(year,month)[1]).isoformat()
    day,month,year=parts;return date(year+2000 if year<100 else year,month,day).isoformat()

def extract_fields(text,catalog):
    text=normalize_digits(text[:12000]); text='\n'.join(l for l in text.splitlines() if not re.match(r'^\s*[1-5](?:\t\d+){8,}',l))
    values={k:set() for k in FIELDS}; name_evidence=[]; strength_evidence=[]; fuzzy_evidence=[]
    for line in text.splitlines():
        names=[m for m in catalog if re.search(r'\b'+re.escape(m)+r'\b',line,re.I)]
        if re.search(r'\bacetaminophen\b',line,re.I) and 'Paracetamol' in catalog:
            names=[m for m in names if m.casefold()!='acetaminophen']+(['Paracetamol'] if 'Paracetamol' not in names else [])
        strengths=[f'{m[1]} {m[2].lower()}' for m in STRENGTH.finditer(line) if float(m[1])>0 and (m[2].lower() not in ('g','iu') or m[2] in ('g','IU'))]
        # Prioritize the product name/strength line over mentions in warnings.
        label=bool(re.search(r'tablets?|capsules?|composition|contains|\bIP\b|\bBP\b',line,re.I) or strengths)
        for name in names: name_evidence.append((2 if label else 1,name))
        line_hints=[]
        if line:
            for word in re.findall(r'[A-Za-z]{7,30}',line):
                for name in catalog:
                    if ' ' in name or len(name)<7:continue
                    ratio=SequenceMatcher(None,word.casefold(),name.casefold()).ratio()
                    if (.80 if label else .90)<=ratio<1:line_hints.append({'ingredient':name,'observed':word,'similarity':round(ratio*100)})
        fuzzy_evidence.extend(line_hints)
        for st in strengths:
            rank=3 if names or line_hints else 2 if re.search(r'tablets?|capsules?|\bIP\b|\bBP\b',line,re.I) else 1
            if rank>1 or st.split()[-1] not in ('g','iu'):strength_evidence.append((rank,st))
        for match in BATCH.finditer(line):
            val=match[1].upper()
            if any(c.isdigit() for c in val) and val not in ('DATE','NUMBER'): values['batch'].add(val)
        for match in EXP.finditer(line):
            try:values['expiry'].add(expiry_value(match[1]))
            except (ValueError,OverflowError):pass
    for k,ev in [('medicine',name_evidence),('strength',strength_evidence)]:
        if ev: values[k]={v for rank,v in ev if rank==max(x[0] for x in ev)}
    conflicts={k:sorted(v) for k,v in values.items() if len(v)>1}
    r={k:next(iter(v)) if len(v)==1 else '' for k,v in values.items()}
    r.update(strength_rank=max((rank for rank,_ in strength_evidence),default=0),text=text,note='Month/year interpreted as month-end; verify printed expiry.' if r['expiry'] else '',field_conflicts=conflicts,ingredient_hints=sorted(fuzzy_evidence,key=lambda x:-x['similarity'])[:8])
    return r

def read_words(cmd,path,languages,deadline,psm=6):
    remaining=deadline-time.monotonic()
    if remaining<=0: raise subprocess.TimeoutExpired(cmd,55)
    proc=subprocess.run([cmd,str(path),'stdout','-l','+'.join(languages),'--psm',str(psm),'tsv'],capture_output=True,encoding='utf-8',errors='replace',timeout=min(12,remaining),env={**os.environ,'OMP_THREAD_LIMIT':'1'})
    if proc.returncode!=0: raise ValueError('OCR could not read this image. Check the installed language files.')
    return parse_tsv(proc.stdout)

def region_views(im):
    # Independent overlapping horizontal bands work on mixed-orientation printing.
    # Suppress the high-frequency foil texture before OCR rather than sharpening it.
    for angle in (0,270,90,180):
        rot=im.rotate(angle,expand=True); w,h=rot.size
        gray=ImageOps.grayscale(rot)
        # Whole-image blue/purple ink isolation: darken pixels with blue > red.
        r,g,b=rot.split(); blue=ImageChops.subtract(b,r,scale=1,offset=128).point(lambda x:max(0,min(255,255-(x-134)*10)))
        yield (f'ink {angle}',blue,6)
        # Raw grayscale retains letter edges lost during compression/smoothing.
        # Two additional overlapping bands, including local background subtraction.
        raw=gray.crop((int(w*.03),int(h*.70),int(w*.97),int(h*.90)))
        yield (f'raw {angle}',raw,6)
        local=gray.crop((int(w*.03),int(h*.65),int(w*.97),int(h*.82))).filter(ImageFilter.GaussianBlur(2.2))
        adaptive=ImageChops.subtract(local,local.filter(ImageFilter.BoxBlur(25)),scale=1,offset=128).point(lambda x:255 if x>=119 else 0)
        yield (f'adaptive {angle}',adaptive,6)
        # Overlap ensures a name/strength line is not cut at a tile boundary.
        for j,y in enumerate((.70,.45,.15,.0,.30,.60,.80)):
            if y+.20>1.001:continue
            box=(int(w*.03),int(h*y),int(w*.97),min(h,int(h*(y+.20))))
            yield (f'band {angle}/{j}',ImageOps.autocontrast(gray.crop(box).filter(ImageFilter.GaussianBlur(max(1,min(w,h)/1100))),cutoff=1),6)

def brand_text_hints(passes,strength):
    """Only suggest literal coloured-print OCR tokens adjacent to the recognized strength.
    This is not catalogue or pharmaceutical identity evidence. Never auto-fill a brand.
    """
    m=re.fullmatch(r'(\d{1,5}) mg',strength or '')
    if not m:return []
    candidates={}
    for name,text,confidence,_ in passes:
        if not name.startswith('cv red'):continue
        for t in re.finditer(r'(?<![A-Za-z0-9])([A-Z]{4,24})[ -]?'+m[1]+r'(?![0-9])',text):
            word=t[1]
            if word in {'BATCH','TABLET','TABLETS','CAPSULE','CAPSULES','EXPIRY','STRENGTH','CONTAINS','DOSAGE'}:continue
            candidates.setdefault(word+' '+m[1],set()).add(name)
    return [{'text':k,'source':'Printed coloured text (OCR, unverified)'} for k in sorted(candidates,key=lambda k:(-len(candidates[k]),k))[:6]]

def scan_images(b,cmd,extract):
    if not cmd: raise ValueError('Tesseract OCR is not installed. Install it or paste label text.')
    values=b.get('images') if 'images' in b else [b.get('image')]
    if not isinstance(values,list) or not 1<=len(values)<=3: raise ValueError('Choose one to three photos of the same package')
    language=b.get('language','eng'); enhance=b.get('enhance',True); engine=b.get('engine','auto')
    if engine not in ('auto','classic'):raise ValueError('Invalid scanner engine')
    if not isinstance(language,str) or language not in LANGUAGES or not isinstance(enhance,bool): raise ValueError('Invalid OCR options')
    if not SLOTS.acquire(blocking=False): raise ValueError('Another label scan is running. Please retry shortly.')
    try:
        available=installed(cmd); needed=['eng'] if language=='eng' else ['eng',language]
        if not all(x in available for x in needed): raise ValueError('Selected OCR language is not installed on the server. See CAMERA_GUIDE.md.')
        decoded=[decode(v) for v in values]
        if sum(n for _,n in decoded)>MAX_BYTES: raise ValueError('Combined images exceed 6 MB; compress or remove a photo')
        results=[]; deadline=time.monotonic()+55; capabilities=av.capabilities(); use_neural=engine=='auto' and language=='eng' and capabilities['neural']
        with tempfile.TemporaryDirectory() as tmp:
            for i,(im,n) in enumerate(decoded,1):
                image,warnings=prepare(im,enhance); original=im.copy(); original.thumbnail((2400,2400)); photo_deadline=time.monotonic()+max(1,(deadline-time.monotonic())/(len(decoded)-i+1))
                def run(job):
                    name,view,psm=job
                    path=Path(tmp)/f'{i}-{name.replace("/","-")}.png'
                    try:
                        if time.monotonic()>=photo_deadline:return None
                        view.save(path); text,conf=read_words(cmd,path,needed,photo_deadline,psm)
                        return (name,text,conf,extract(parse_text(text)))
                    except (ValueError,OSError,subprocess.TimeoutExpired):return None
                # Run optional neural text detection concurrently, preserving the classic time budget.
                neural_pool=ThreadPoolExecutor(max_workers=1) if use_neural else None
                future=neural_pool.submit(av.neural_read,original,min(18,max(1,photo_deadline-time.monotonic()))) if neural_pool else None
                initial=run(('primary',image,6)); passes=[initial] if initial else []
                r=initial[3] if initial else {k:'' for k in FIELDS}; confidence=initial[2] if initial else None
                if enhance and (confidence is None or confidence<70 or not all(r[k] for k in FIELDS)) and photo_deadline-time.monotonic()>1:
                    # Give every orientation a chance, including sideways date stamps even
                    # if the primary pass recognized a strength. Keep workers bounded.
                    views=list(region_views(original)); priority=lambda v:(0 if v[0].startswith(('ink','raw','adaptive')) else 1 if '/0' in v[0] else 2 if '/1' in v[0] else 3)
                    views.sort(key=priority)
                    if engine=='auto' and capabilities['opencv']:
                        try:
                            cv_views=list(av.views(original))
                            views=views[:12]+cv_views+views[12:]
                        except Exception:warnings.append('OpenCV preprocessing unavailable for this photo; original retained.')
                    # For partly readable simple labels, avoid noisy secondary passes unless
                    # primary confidence is poor; preserve complementary-view behaviour.
                    if confidence is not None and confidence>=85 and any(r[k] for k in FIELDS):views=[]
                    if views:
                        with ThreadPoolExecutor(max_workers=3) as pool:
                            passes.extend(p for p in pool.map(run,views) if p)
                        warnings.append('Additional foil-text and rotated ink readings used. Verify against the package.')
                elif not enhance and not any(r[k] for k in FIELDS):
                    for angle in (90,270,180):
                        p=run((f'rot {angle}',image.rotate(angle,expand=True),6))
                        if p:passes.append(p)
                        if p and sum(bool(p[3][k]) for k in FIELDS)>=2:break
                if future:
                    try:
                        neural,note=future.result();warnings.append(note)
                        if neural:passes.append(('neural',neural[0],neural[1],extract(parse_text(neural[0]))))
                    finally:neural_pool.shutdown(wait=True)
                elif engine=='auto' and language=='eng':warnings.append('Neural OCR not installed; using Tesseract. See ADVANCED_SCANNER.md.')
                elif engine=='auto':warnings.append('Regional language selected: using Tesseract language models.')
                package_codes=av.codes(original) if engine=='auto' else []
                combined={}; conflicts={}; hints=[]
                for name,text,conf,parsed in passes:
                    hints.extend(parsed.get('ingredient_hints',[]))
                for k in FIELDS:
                    # Do not vote away disagreement. No numeric values taken from OCR metadata.
                    relevant=passes
                    if k=='strength':
                        best=max((p[3].get('strength_rank',0) for p in passes),default=0)
                        relevant=[p for p in passes if p[3].get('strength_rank',0)==best and (best>=2 or (p[2] or 0)>=70)]
                    options={p[3][k].casefold():p[3][k] for p in relevant if p[3][k]}
                    for p in relevant:
                        for v in p[3].get('field_conflicts',{}).get(k,[]):options[v.casefold()]=v
                    combined[k]=next(iter(options.values())) if len(options)==1 else ''
                    if k=='batch' and combined[k]:
                        supporting=[p for p in passes if p[3].get(k)==combined[k]]
                        if len(supporting)<2 and not any((p[2] or 0)>=75 for p in supporting):
                            warnings.append('Uncertain batch text: '+combined[k]+'. Enter the verified batch manually.'); combined[k]=''
                    if len(options)>1:conflicts[k]=list(options.values())
                if conflicts:warnings.append('OCR readings disagree on '+', '.join(conflicts)+'. These fields were cleared.')
                if confidence is None or confidence<70:warnings.append('Low or unavailable primary OCR confidence. Verify every character.')
                if not passes:warnings.append('No readable text detected; try a closer photograph.')
                # Prioritize useful text containing a medicine/strength/date or a spelling hint.
                useful=sorted(passes,key=lambda p:(-sum(bool(p[3][k]) for k in FIELDS),-bool(p[3].get('ingredient_hints')),-(p[2] or 0)))
                joined='\n'.join(dict.fromkeys(p[1] for p in useful if p[1]))[:12000]
                results.append({'photo':i,'warnings':warnings,**combined,'text':joined,'note':'Month/year interpreted as month-end; verify printed expiry.' if combined['expiry'] else '', 'word_confidence':confidence,'rotation':0,'field_conflicts':conflicts,'strength_rank':max((p[3].get('strength_rank',0) for p in passes),default=0),'ingredient_hints':hints[:80],'engines':list(dict.fromkeys('RapidOCR' if p[0]=='neural' else 'OpenCV + Tesseract' if p[0].startswith('cv ') else 'Tesseract' for p in passes)), 'codes':package_codes,'brand_text_hints':brand_text_hints(passes,combined['strength'])})
        merged={}; conflicts={}; hints=[]
        for k in FIELDS:
            relevant=results
            if k=='strength':
                best=max((r['strength_rank'] for r in results if r[k] or k in r['field_conflicts']),default=0)
                relevant=[r for r in results if r['strength_rank']==best]
            options={r[k].casefold():r[k] for r in relevant if r[k]}
            for r in relevant:
                for v in r['field_conflicts'].get(k,[]):options[v.casefold()]=v
            merged[k]=next(iter(options.values())) if len(options)==1 else ''
            if len(options)>1:conflicts[k]=list(options.values())
        for r in results:hints.extend(r['ingredient_hints'])
        notes=list(dict.fromkeys(r['note'] for r in results if r['note']))
        if conflicts:notes.append('OCR readings disagree. Conflicting fields were cleared; compare the physical package.')
        if len(results)>1:notes.append('Confirm every photo is of the same package and batch.')
        if not merged['medicine'] and hints:notes.append('Similar ingredient spelling found. Choose or enter only after checking the printed label; a generic match does not establish the brand.')
        return {**merged,'text':'\n\n'.join(r['text'] for r in results)[:12000],'note':' '.join(notes),'photos':results,'conflicts':conflicts,'language':language,'ingredient_hints':sorted(hints,key=lambda x:-x['similarity'])[:30],'engines':list(dict.fromkeys(e for r in results for e in r['engines'])), 'codes':list({(x['format'],x['text']):x for r in results for x in r['codes']}.values())[:12], 'brand_text_hints':list({x['text']:x for r in results for x in r['brand_text_hints']}.values())[:6]}
    finally:SLOTS.release()
