"""Reference catalogue. Clinical screening remains separate from catalogue data."""
import csv, json, re, sqlite3, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone
from pathlib import Path

RX_SOURCE='https://lhncbc.nlm.nih.gov/RxNav/APIs/api-RxNorm.getAllConceptsByTTY.html'
INDIA_SOURCE='https://www.nrces.in/services/national-releases'
FDA_SOURCE='https://open.fda.gov/apis/drug/label/'
# Illustrative starter records for a fictional workspace, NOT an official release.
# Structured strengths are examples, not prescribing recommendations.
STARTER=[('Paracetamol','500 mg','tablet','Crocin 500'),('Paracetamol','650 mg','tablet','Dolo 650'),('Metformin','500 mg','tablet','Glycomet 500'),('Amlodipine','5 mg','tablet','Amlong 5'),('Atorvastatin','10 mg','tablet','Atorva 10'),('Telmisartan','40 mg','tablet','Telma 40'),('Warfarin','2 mg','tablet',''),('Aspirin','75 mg','tablet',''),('Ibuprofen','200 mg','tablet',''),('Lisinopril','5 mg','tablet',''),('Potassium chloride','','',''),('Sildenafil','','',''),('Nitroglycerin','','',''),('Levothyroxine','','',''),('Vitamin D','','',''),('Amoxicillin','','',''),('Losartan','','',''),('Enalapril','','',''),('Hydrochlorothiazide','','',''),('Furosemide','','',''),('Spironolactone','','',''),('Clopidogrel','','',''),('Pantoprazole','','',''),('Omeprazole','','',''),('Rosuvastatin','','',''),('Bisoprolol','','',''),('Atenolol','','',''),('Glimepiride','','',''),('Sitagliptin','','',''),('Cetirizine','','',''),('Azithromycin','','',''),('Calcium carbonate','','',''),('Ferrous sulfate','','',''),('Cyanocobalamin','','',''),('Folic acid','','',''),('Acetaminophen','','','')]

# Published code/name examples, manually transcribed; not a current RxNorm release.
RX_SAMPLES=[('161','acetaminophen','https://www.nlm.nih.gov/pubs/techbull/mj20/brief/mj20_rxnorm_may_2020_release.html'),('17767','amlodipine','https://lhncbc-portal.lhcaws-prod-pub.nlm.nih.gov/MOR/RxTerms/index.html'),('11289','warfarin','https://mor.nlm.nih.gov/RxNav/search?searchBy=RXCUI&searchTerm=11289'),('6809','metformin','https://zitniklab.hms.harvard.edu/ToolUniverse/tools/rxnorm_extended_tools.html'),('1191','aspirin','https://docs.medintell.co/coding-standards/rxnorm/'),('83367','atorvastatin','https://docs.medintell.co/coding-standards/rxnorm/')]

def stamp(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def clean(s): return ' '.join(str(s or '').strip().split())
def norm(s): return clean(s).casefold()
def normalize_ingredient(s):
 s=norm(s)
 return 'paracetamol' if s=='acetaminophen' else s

def migrate(c):
 c.executescript('''CREATE TABLE IF NOT EXISTS drug_catalog(id INTEGER PRIMARY KEY, source TEXT NOT NULL, code TEXT NOT NULL, name TEXT NOT NULL, ingredient TEXT NOT NULL DEFAULT '', strength TEXT NOT NULL DEFAULT '', form TEXT NOT NULL DEFAULT '', brand TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL, source_url TEXT NOT NULL, updated TEXT NOT NULL, UNIQUE(source,code));
 CREATE INDEX IF NOT EXISTS drug_name_idx ON drug_catalog(name COLLATE NOCASE);
 CREATE INDEX IF NOT EXISTS drug_ingredient_idx ON drug_catalog(ingredient COLLATE NOCASE);
 CREATE INDEX IF NOT EXISTS drug_brand_idx ON drug_catalog(brand COLLATE NOCASE);
 CREATE TABLE IF NOT EXISTS drug_id_highwater(id INTEGER PRIMARY KEY CHECK(id=1), max_id INTEGER NOT NULL);
 CREATE TABLE IF NOT EXISTS drug_sync(source TEXT PRIMARY KEY, updated TEXT NOT NULL, count INTEGER NOT NULL, release TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS drug_references(entity TEXT NOT NULL, entity_id INTEGER NOT NULL, snapshot TEXT NOT NULL, actor TEXT NOT NULL, recorded TEXT NOT NULL, PRIMARY KEY(entity,entity_id));''')
 if not c.execute("SELECT 1 FROM drug_catalog WHERE source='Starter' LIMIT 1").fetchone():
  c.executemany('INSERT INTO drug_catalog(source,code,name,ingredient,strength,form,brand,kind,source_url,updated) VALUES(?,?,?,?,?,?,?,?,?,?)', [('Starter',f'CB-{i+1}',b or ' '.join(filter(None,[g,s,f])),g,s,f,b,'Illustrative','',stamp()) for i,(g,s,f,b) in enumerate(STARTER)])

 if not c.execute("SELECT 1 FROM drug_sync WHERE source='RxNorm'").fetchone() and not c.execute("SELECT 1 FROM drug_catalog WHERE source='RxNorm sample'").fetchone():
  c.executemany('INSERT INTO drug_catalog(source,code,name,ingredient,strength,form,brand,kind,source_url,updated) VALUES(?,?,?,?,?,?,?,?,?,?)',[('RxNorm sample',code,name,name,'','','','Published ingredient example',url,stamp()) for code,name,url in RX_SAMPLES])

 # Optional SQLite FTS5 trigram index preserves substring matching for eligible ASCII terms.
 try:
  exists=c.execute("SELECT 1 FROM sqlite_master WHERE name='drug_fts'").fetchone()
  c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS drug_fts USING fts5(name,ingredient,brand,code,strength,content='drug_catalog',content_rowid='id',tokenize='trigram')")
  c.executescript("""CREATE TRIGGER IF NOT EXISTS drug_fts_insert AFTER INSERT ON drug_catalog BEGIN INSERT INTO drug_fts(rowid,name,ingredient,brand,code,strength) VALUES(new.id,new.name,new.ingredient,new.brand,new.code,new.strength); END;
  CREATE TRIGGER IF NOT EXISTS drug_fts_delete AFTER DELETE ON drug_catalog BEGIN INSERT INTO drug_fts(drug_fts,rowid,name,ingredient,brand,code,strength) VALUES('delete',old.id,old.name,old.ingredient,old.brand,old.code,old.strength); END;
  CREATE TRIGGER IF NOT EXISTS drug_fts_update AFTER UPDATE ON drug_catalog BEGIN INSERT INTO drug_fts(drug_fts,rowid,name,ingredient,brand,code,strength) VALUES('delete',old.id,old.name,old.ingredient,old.brand,old.code,old.strength); INSERT INTO drug_fts(rowid,name,ingredient,brand,code,strength) VALUES(new.id,new.name,new.ingredient,new.brand,new.code,new.strength); END;""")
  if not exists: c.execute("INSERT INTO drug_fts(drug_fts) VALUES('rebuild')")
 except sqlite3.OperationalError as e:
  if not any(x in str(e).lower() for x in ('no such module','no such tokenizer','error in tokenizer')): raise
  for trigger in ('drug_fts_insert','drug_fts_delete','drug_fts_update'): c.execute('DROP TRIGGER IF EXISTS '+trigger)


def asdict(row): return dict(row) if row else None
def by_id(c,i):
 try: i=int(i)
 except (TypeError,ValueError): raise ValueError('Invalid catalogue reference')
 r=asdict(c.execute('SELECT * FROM drug_catalog WHERE id=?',(i,)).fetchone())
 if not r: raise ValueError('Catalogue record no longer available; select again')
 return r

def stats(c):
 return {'sources':[dict(x) for x in c.execute('SELECT source,count(*) count FROM drug_catalog GROUP BY source ORDER BY source')], 'sync':[dict(x) for x in c.execute('SELECT * FROM drug_sync ORDER BY source')]}

def search(c,q,offset=0,source='All'):
 q=clean(q); offset=max(0,min(int(offset),200000)); args=[]; where=[]
 if len(q)>100: raise ValueError('Search is too long')
 if source!='All': where.append('source=?'); args.append(source)
 tokens=q.split()[:8]
 # Only this verified spelling synonym is expanded; never equate brands or strengths.
 # The trigram prefilter must not exclude the alternative spelling.
 aliases={'paracetamol':'acetaminophen','acetaminophen':'paracetamol'}
 eligible=[t for t in tokens if re.fullmatch(r'[A-Za-z0-9]{3,}',t) and t.casefold() not in aliases]
 if eligible and c.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='drug_fts_insert'").fetchone():
  where.append('id IN (SELECT rowid FROM drug_fts WHERE drug_fts MATCH ?)'); args.append(' AND '.join('"'+t+'"' for t in eligible))
 for tok in tokens:
  alternatives=[tok]+([aliases[tok.casefold()]] if tok.casefold() in aliases else [])
  terms=[]
  for term in alternatives:
   pat='%'+term.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
   terms.append("(name LIKE ? ESCAPE '\\' OR ingredient LIKE ? ESCAPE '\\' OR brand LIKE ? ESCAPE '\\' OR code LIKE ? ESCAPE '\\' OR strength LIKE ? ESCAPE '\\')"); args += [pat]*5
  where.append('('+' OR '.join(terms)+')')
 clause=' WHERE '+' AND '.join(where) if where else ''
 data=[dict(r) for r in c.execute('SELECT * FROM drug_catalog'+clause+' ORDER BY CASE WHEN name=? COLLATE NOCASE OR brand=? COLLATE NOCASE OR code=? THEN 0 WHEN ingredient=? COLLATE NOCASE THEN 1 ELSE 2 END, name COLLATE NOCASE, id LIMIT 31 OFFSET ?',(*args,q,q,q,q,offset))]
 return {'items':data[:30],'more':len(data)>30,'offset':offset}

def suggestions(c,text):
 # Exact token boundaries only; never silently replace an OCR result.
 words=re.findall(r'[A-Za-z][A-Za-z0-9-]*',text[:12000]); terms=set()
 for i in range(min(len(words),200)):
  for j in range(1,4): terms.add(norm(' '.join(words[i:i+j])))
 terms={x for x in terms if len(x)>=4}
 if not terms: return []
 # Use bounded terms and indexed equality, never scan entire reference catalogue in Python.
 found={}
 for term in sorted(terms,key=lambda x:(-len(x),x))[:250]:
  for r in c.execute('SELECT * FROM drug_catalog WHERE name=? COLLATE NOCASE OR brand=? COLLATE NOCASE OR ingredient=? COLLATE NOCASE ORDER BY CASE WHEN brand=? COLLATE NOCASE THEN 0 ELSE 1 END LIMIT 6',(term,term,term,term)):
   found.setdefault(r['id'],dict(r))
   if len(found)>=12: return list(found.values())
 return list(found.values())

def reference(c,b,pilot=False):
 if not b.get('catalog_id'): return None
 r=by_id(c,b['catalog_id'])
 if pilot and r['source']=='Starter': raise ValueError('Illustrative catalogue records cannot be attached in pilot mode; use a licensed or official reference or enter verified details manually.')
 if b.get('catalog_confirm') not in (True,'on'): raise ValueError('Confirm the catalogue reference against the actual package or prescription')
 # Do not permit a structured reference to silently disagree with entered fields.
 if r['ingredient'] and normalize_ingredient(b.get('medicine'))!=normalize_ingredient(r['ingredient']): raise ValueError('Entered medicine differs from selected ingredient; clear reference or correct the entry')
 if r['strength'] and norm(b.get('strength'))!=norm(r['strength']): raise ValueError('Entered strength differs from selected reference')
 if r['form'] and b.get('form') and norm(b['form'])!=norm(r['form']): raise ValueError('Entered form differs from selected reference')
 if not r['ingredient'] or re.search(r'[+;/]',r['ingredient']): raise ValueError('Reference lacks a single verified ingredient; record the verified generic manually instead')
 return r

def record_reference(c,entity,i,r,actor):
 if not r: return
 old=c.execute('SELECT snapshot FROM drug_references WHERE entity=? AND entity_id=?',(entity,i)).fetchone()
 if old:
  prior=json.loads(old[0]);
  if (prior['source'],prior['code'])!=(r['source'],r['code']): raise ValueError('Existing batch has a different catalogue reference')
  return
 c.execute('INSERT INTO drug_references VALUES(?,?,?,?,?)',(entity,i,json.dumps(r,ensure_ascii=False),actor,stamp()))

def references(c):
 return [{'entity':x['entity'],'entity_id':x['entity_id'],'reference':json.loads(x['snapshot'])} for x in c.execute('SELECT * FROM drug_references')]

def alias_ingredients(c,medicine,starter=False):
 m=norm(medicine)
 if not m: return {m}
 # Match exact brand only; ambiguity/combination is NOT a mapping.
 hits=[r[0] for r in c.execute("SELECT DISTINCT ingredient FROM drug_catalog WHERE brand=? COLLATE NOCASE AND ingredient!='' AND (source!='Starter' OR ?)",(m,int(starter)))]
 if not hits: return {normalize_ingredient(m)}
 vals={normalize_ingredient(x) for x in hits}
 if len(vals)!=1 or any(re.search(r'[+;/]',x) for x in vals): return {normalize_ingredient(m)}
 return vals|{normalize_ingredient(m)}

def request_json(base,params,max_bytes=100_000_000):
 url=base+'?'+urllib.parse.urlencode(params)
 req=urllib.request.Request(url,headers={'User-Agent':'CareBridge-Reference/3.0','Accept':'application/json'})
 with urllib.request.urlopen(req,timeout=25) as resp:
  data=resp.read(max_bytes+1)
 if len(data)>max_bytes: raise ValueError('Source response exceeded size limit')
 return json.loads(data)

def fetch_rxnorm():
 # The API returns public RXNORM concepts, not the licensed UMLS vocabulary.
 p=request_json('https://rxnav.nlm.nih.gov/REST/allconcepts.json',{'tty':'IN SCD SBD BN'})
 concepts=p['minConceptGroup']['minConcept']; result=[]
 for x in concepts:
  tty=x['tty']; code=clean(x['rxcui']); name=clean(x['name'])
  if tty not in ('IN','SCD','SBD','BN') or not code.isdigit() or not name: continue
  # Do not infer structured ingredients or strength from product display strings.
  result.append(('RxNorm',code,name,name if tty=='IN' else '', '', '', name if tty=='BN' else '',tty,RX_SOURCE,stamp()))
 if len(result)<100: raise ValueError('RxNorm response appears incomplete; existing data retained')
 return result

def replace_source(c,source,records,release):
 if not records: raise ValueError('No records to import')
 if any(x[0]!=source for x in records): raise ValueError('Source mismatch')
 # Preserve stable IDs for records which are still present; references are immutable snapshots.
 c.execute('CREATE TEMP TABLE IF NOT EXISTS incoming_drugs(code TEXT PRIMARY KEY)'); c.execute('DELETE FROM incoming_drugs')
 c.executemany('INSERT INTO incoming_drugs VALUES(?)',[(x[1],) for x in records])
 # Never recycle a removed reference ID during later refreshes.
 high=c.execute('SELECT max_id FROM drug_id_highwater WHERE id=1').fetchone()
 base=max(high[0] if high else 0,c.execute('SELECT coalesce(max(id),0) FROM drug_catalog').fetchone()[0]); ids={r['code']:r['id'] for r in c.execute('SELECT code,id FROM drug_catalog WHERE source=?',(source,))}; numbered=[]
 for x in records:
  i=ids.get(x[1])
  if i is None: base+=1; i=base
  numbered.append((i,*x))
 c.execute('INSERT INTO drug_id_highwater VALUES(1,?) ON CONFLICT(id) DO UPDATE SET max_id=excluded.max_id',(base,))
 c.executemany('''INSERT INTO drug_catalog(id,source,code,name,ingredient,strength,form,brand,kind,source_url,updated) VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(source,code) DO UPDATE SET name=excluded.name,ingredient=excluded.ingredient,strength=excluded.strength,form=excluded.form,brand=excluded.brand,kind=excluded.kind,source_url=excluded.source_url,updated=excluded.updated''',numbered)
 c.execute('DELETE FROM drug_catalog WHERE source=? AND code NOT IN (SELECT code FROM incoming_drugs)',(source,))
 if source=='RxNorm': c.execute("DELETE FROM drug_catalog WHERE source='RxNorm sample'")
 c.execute('INSERT INTO drug_sync VALUES(?,?,?,?) ON CONFLICT(source) DO UPDATE SET updated=excluded.updated,count=excluded.count,release=excluded.release',(source,stamp(),len(records),release))

def read_india(path,release):
 with open(path,encoding='utf-8-sig',newline='') as f:
  return read_india_stream(f,'\t' if str(path).lower().endswith('.tsv') else ',')

def read_india_stream(f,delimiter=','):
 reader=csv.DictReader(f,delimiter=delimiter)
 required={'code','name','ingredient','strength','form','brand'}
 if not required.issubset(reader.fieldnames or []) or len(set(reader.fieldnames or []))!=len(reader.fieldnames or []): raise ValueError('Required unique headers: '+', '.join(sorted(required)))
 out=[]; seen=set()
 for n,x in enumerate(reader,2):
  if None in x or any(x.get(k) is None for k in required): raise ValueError(f'Invalid catalogue row {n}')
  code,name,g,s,form,b=(clean(x[k]) for k in ('code','name','ingredient','strength','form','brand'))
  if not code or not name or len(code)>80 or any(len(v)>300 for v in (name,g,s,form,b)): raise ValueError(f'Invalid catalogue row {n}')
  if code in seen: raise ValueError('Duplicate source code; import cancelled')
  seen.add(code); out.append(('CDCI local import',code,name,g,s,form,b,'Imported',INDIA_SOURCE,stamp()))
 if not out: raise ValueError('No records to import')
 return out

def label_lookup(record):
 # Only a selected generic name, never resident data or OCR text, leaves the server.
 q=record.get('ingredient','')
 if record['source']=='Starter': raise ValueError('Select an official or imported generic reference for online lookup')
 if not q or not re.fullmatch(r'[A-Za-z0-9 .()\-]{2,100}',q): raise ValueError('Select a single generic ingredient reference')
 if norm(q)=='paracetamol': q='acetaminophen'
 try: data=request_json('https://api.fda.gov/drug/label.json',{'search':'openfda.generic_name:"'+q+'"','limit':5},max_bytes=8_000_000)
 except urllib.error.HTTPError as e:
  if e.code==404: return {'labels':[],'source':FDA_SOURCE}
  raise ValueError('FDA lookup unavailable; retry later') from e
 except (OSError,ValueError) as e: raise ValueError('FDA lookup unavailable; offline catalogue is unaffected') from e
 out=[]
 for item in data.get('results',[]):
  meta=item.get('openfda',{}); generics=meta.get('generic_name',[])
  if not any(norm(g)==norm(q) for g in generics): continue
  setid=clean(item.get('set_id')); link='https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid='+setid if re.fullmatch(r'[0-9a-fA-F-]{36}',setid) else FDA_SOURCE
  # Source excerpts, explicitly reference-only, not automated interaction judgments.
  sections={key:'\n'.join(item.get(key,[]))[:2500] for key in ('boxed_warning','contraindications','warnings','warnings_and_cautions','drug_interactions') if item.get(key)}
  out.append({'brand':', '.join(meta.get('brand_name',[])),'generic':', '.join(generics),'manufacturer':', '.join(meta.get('manufacturer_name',[])),'effective_time':item.get('effective_time',''),'url':link,'sections':sections})
 return {'labels':out,'source':FDA_SOURCE}

def advanced_suggestions(c,result):
 """Bounded fuzzy suggestions, never a positive identity or automatic field replacement."""
 from difflib import SequenceMatcher
 text=result.get('text','')[:12000]; exact=suggestions(c,text); strength=norm(result.get('strength','')); candidates={}
 def add(r,score,kind):
  r=dict(r); mismatch=bool(strength and r['strength'] and norm(r['strength'])!=strength)
  score-=25 if mismatch else 0
  if r['id'] not in candidates or score>candidates[r['id']]['match_score']:
   candidates[r['id']]={**r,'match_score':round(score),'match_kind':kind,'strength_conflict':mismatch}
 for r in exact:
  # Ingredient matches do not identify a different branded product.
  brand_printed=bool(r['brand'] and re.search(r'(?<!\w)'+re.escape(r['brand'])+r'(?!\w)',text,re.I))
  kind='Exact brand text — verify' if brand_printed else 'Ingredient reference only — brand not identified' if r['brand'] else 'Exact label text'
  add(r,100 if brand_printed or not r['brand'] else 87,kind)
 # Contextual spelling hints survive long, noisy OCR transcripts and do not depend on FTS5.
 for hint in result.get('ingredient_hints',[])[:30]:
  for r in c.execute("SELECT * FROM drug_catalog WHERE ingredient=? COLLATE NOCASE ORDER BY CASE WHEN strength=? COLLATE NOCASE THEN 0 ELSE 1 END,CASE WHEN brand='' THEN 0 ELSE 1 END LIMIT 12",(hint['ingredient'],strength)):
   add(r,hint['similarity']*.92,'Similar spelling — ingredient only; verify package brand')
 # Fuzzy shortlist from bounded indexed trigram queries; avoid entire catalogue scan.
 words=list(dict.fromkeys(w.casefold() for w in re.findall(r'[A-Za-z][A-Za-z-]{4,30}',text)))[:24]
 ignore={'batch','expiry','tablets','capsules','manufactured','medicine','expiration','storage','composition','contains','strength','warning','prescription'}
 fts=c.execute("SELECT 1 FROM sqlite_master WHERE name='drug_fts_insert'").fetchone()
 if fts:
  for word in words:
   if word in ignore: continue
   grams=list(dict.fromkeys(word[i:i+3] for i in range(len(word)-2)))[:20]
   if not grams: continue
   q=' OR '.join('"'+g+'"' for g in grams if g.isalnum())
   if not q: continue
   for r in c.execute('SELECT d.* FROM drug_fts JOIN drug_catalog d ON d.id=drug_fts.rowid WHERE drug_fts MATCH ? ORDER BY rank LIMIT 55',(q,)):
    tokens=re.findall(r'[a-z][a-z-]{3,}',norm(' '.join((r['name'],r['brand'],r['ingredient']))))
    ratio=max((SequenceMatcher(None,word,t).ratio() for t in tokens),default=0)
    if ratio>=.80: add(r,ratio*85,'Similar spelling — verify')
 return sorted(candidates.values(),key=lambda r:(-r['match_score'],r['name'],r['id']))[:12]
