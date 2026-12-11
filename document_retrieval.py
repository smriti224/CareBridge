"""Bounded, on-demand lexical retrieval from existing encrypted demo PDFs.
No persistent plaintext index, model downloads, remote requests or execution of PDF actions.
PDF parsing occurs in a short-lived worker; not a hardened malicious-file sandbox.
"""
import hashlib, hmac, json, re, subprocess, sys, unicodedata
from pathlib import Path

MAX_DOCS=3
MAX_EXCERPTS=3
MAX_TEXT=12000
MAX_PAGES=5
WORKER=Path(__file__).resolve().with_name('document_retrieval.py')
STOP=set('a an and the in of on at to is was were for from by what which how about this that these those resident patient please summarize document pdf records show me tell'.split())

def words(text):
    # Preserve Indic vowel marks and other Unicode combining characters.
    text=unicodedata.normalize('NFKC',text).casefold()
    groups=[]; current=[]
    for ch in text:
        if ch.isalnum() or unicodedata.category(ch).startswith('M'):
            current.append(ch)
        elif current:
            groups.append(''.join(current));current=[]
    if current:groups.append(''.join(current))
    return {w for w in groups if len(w)>1 and w not in STOP}

def encrypted_inputs(c,rid):
    # Called only after authorization. Do not decrypt, parse or wait under the DB lock.
    return [dict(r) for r in c.execute("SELECT id,title,filename,payload,sha256 FROM documents WHERE resident_id=? AND deleted_at='' AND lower(filename) LIKE ? ORDER BY id DESC LIMIT ?",(rid,'%.pdf',MAX_DOCS))]

def extract_pdf(raw):
    if not raw.startswith(b'%PDF-') or len(raw)>2_000_000: return []
    try:
        p=subprocess.run([sys.executable,str(WORKER),'--extract'],input=raw,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=6,check=True)
        if len(p.stdout)>100000:return []
        return json.loads(p.stdout)
    except (OSError,ValueError,subprocess.SubprocessError):return []

def retrieve(records,question):
    import community as co
    if not records:return 'No eligible PDF documents found for this resident.',[]
    try: cipher=co.doc_cipher()
    except ValueError:return 'PDF text unavailable: document encryption key is not configured.',[]
    query=words(question); candidates=[]; extracted=0
    for r in records:
        try:
            raw=cipher.decrypt(r['payload'])
            if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),r['sha256']):continue
            pages=extract_pdf(raw)
        except Exception:
            # A damaged, encrypted or inaccessible document is not source evidence.
            continue
        if pages:extracted+=1
        for page,text in pages:
            text=' '.join(text.split())
            # Small overlapping windows, with query term overlap; no semantic/embedding claims.
            for offset in range(0,min(len(text),MAX_TEXT),420):
                excerpt=text[offset:offset+540].strip()
                if not excerpt:continue
                score=len(query & words(excerpt))
                candidates.append((score,r['id'],page,offset,r['title'][:100],excerpt))
    if not candidates:return 'PDF text unavailable or image-only. Install optional pypdf and verify readable text; open the original document for review.',[]
    ranked=sorted(candidates,key=lambda x:(-x[0],-x[1],x[2],x[3]))
    # If no exact keywords match, report that rather than guessing relevance.
    ranked=[x for x in ranked if x[0]>0]
    if not ranked:return 'No matching PDF text in the bounded search; open the original document for review.',[]
    selected=[]; seen=set()
    for score,i,page,offset,title,excerpt in ranked:
        # Prefer different pages; avoid repeating overlapping excerpts.
        if (i,page) in seen:continue
        seen.add((i,page));selected.append({'document_id':i,'page':page,'title':title,'excerpt':excerpt})
        if len(selected)>=MAX_EXCERPTS:break
    return f'PDF excerpts: searched {extracted} readable document(s), up to {MAX_DOCS} recent PDFs / {MAX_PAGES} pages each. Unverified document text, not clinical instructions.',selected

def worker():
    try:
        from pypdf import PdfReader
        from io import BytesIO
        raw=sys.stdin.buffer.read(2_000_001)
        if len(raw)>2_000_000:return
        reader=PdfReader(BytesIO(raw),strict=False)
        if reader.is_encrypted:return
        pages=[]; remaining=MAX_TEXT
        for i,page in enumerate(reader.pages):
            if i>=MAX_PAGES or remaining<=0:break
            text=(page.extract_text() or '')[:remaining]
            remaining-=len(text);pages.append([i+1,text])
        sys.stdout.write(json.dumps(pages,ensure_ascii=True))
    except Exception:
        sys.stdout.write('[]')

if __name__=='__main__' and '--extract' in sys.argv:worker()
