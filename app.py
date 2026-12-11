"""CareBridge: local, dependency-free medication workflow demonstration."""
import gzip, base64, csv, hashlib, hmac, io, json, os, re, secrets, shutil, sqlite3, subprocess, tempfile, threading, time
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import sys
if __name__=="__main__": sys.modules["app"]=sys.modules[__name__]
import operations as ops
import drug_catalog as dc
import community as co
import india as ind
import drug_jobs as dj
import label_scan as ls
import family_reports as fr
ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get('CAREBRIDGE_DB', ROOT/'data'/('pilot.db' if os.getenv('CAREBRIDGE_MODE')=='pilot' else 'carebridge.db')))
LOCK=threading.RLock(); SESSIONS={}; LOGIN_FAILURES={}
ROLES={'admin','doctor','caregiver','family'}
RULES=[('warfarin','aspirin','Increased bleeding risk.','https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=a2f6c9f7-87dc-7428-e053-2995a90a1de6'),('warfarin','ibuprofen','Increased bleeding risk.','https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=a2f6c9f7-87dc-7428-e053-2995a90a1de6'),('lisinopril','potassium chloride','Potentially increased serum potassium.','https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=9b2c04b9-783b-416f-9a2a-179ab8f9036e'),('sildenafil','nitroglycerin','Potential severe hypotension; contraindicated combination.','https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=cac4f544-536c-4886-a379-99eed2d35240')]
CATALOG=['Amlodipine','Metformin','Paracetamol','Atorvastatin','Warfarin','Aspirin','Ibuprofen','Lisinopril','Potassium chloride','Sildenafil','Nitroglycerin','Levothyroxine','Vitamin D','Amoxicillin']
SCHEMA='''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, name TEXT, role TEXT, salt TEXT, password TEXT);
CREATE TABLE IF NOT EXISTS residents(id INTEGER PRIMARY KEY, name TEXT NOT NULL, age INTEGER, room TEXT, conditions TEXT, allergies TEXT, notes TEXT);
CREATE TABLE IF NOT EXISTS prescriptions(id INTEGER PRIMARY KEY, resident_id INTEGER REFERENCES residents(id), medicine TEXT, strength TEXT, units INTEGER CHECK(units>0), times TEXT, instructions TEXT, start TEXT, active INTEGER DEFAULT 1, approved_by TEXT);
CREATE TABLE IF NOT EXISTS stock(id INTEGER PRIMARY KEY, medicine TEXT, strength TEXT, batch TEXT, expiry TEXT, quantity INTEGER CHECK(quantity>=0), UNIQUE(medicine,strength,batch));
CREATE TABLE IF NOT EXISTS doses(id INTEGER PRIMARY KEY, rx_id INTEGER REFERENCES prescriptions(id), day TEXT, at TEXT, status TEXT DEFAULT 'Pending', staff TEXT DEFAULT '', recorded TEXT DEFAULT '', note TEXT DEFAULT '', UNIQUE(rx_id,day,at));
CREATE TABLE IF NOT EXISTS movements(id INTEGER PRIMARY KEY, dose_id INTEGER REFERENCES doses(id), stock_id INTEGER REFERENCES stock(id), units INTEGER);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, at TEXT, actor TEXT, action TEXT, detail TEXT);'''
class ClosingConnection(sqlite3.Connection):
 def __exit__(self,*exc):
  try: return super().__exit__(*exc)
  finally: self.close()
def conn():
 DB.parent.mkdir(parents=True,exist_ok=True); c=sqlite3.connect(DB,factory=ClosingConnection); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA busy_timeout=5000'); return c
def rows(c,q,args=()): return [dict(r) for r in c.execute(q,args)]
def one(c,q,args=()):
 r=c.execute(q,args).fetchone(); return dict(r) if r else None
def today(): return ind.local_date().isoformat()
def now(): return ind.local_now().isoformat(timespec='seconds')
def pw_hash(p,s): return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),240000).hex()
def audit(c,u,a,d):
 c.execute('INSERT INTO audit(at,actor,action,detail) VALUES(?,?,?,?)',(now(),u,a,d)); co.chain_append(c)
def init():
 with LOCK,conn() as c:
  c.execute('PRAGMA journal_mode=WAL'); c.executescript(SCHEMA); ops.migrate(c); dc.migrate(c); co.migrate(c); ind.migrate(c); dj.migrate(c); fr.migrate(c)
  c.executescript("""CREATE INDEX IF NOT EXISTS doses_day_status ON doses(day,status,at);
  CREATE INDEX IF NOT EXISTS rx_resident_active ON prescriptions(resident_id,active);
  CREATE INDEX IF NOT EXISTS stock_expiry_idx ON stock(quarantined,expiry);
  CREATE INDEX IF NOT EXISTS drug_source_name_idx ON drug_catalog(source,name COLLATE NOCASE,id);""")
  if c.execute('SELECT count(*) FROM users').fetchone()[0]: return
  if ops.bootstrap(c): return
  for role,name in [('admin','Ananya Rao'),('doctor','Dr. Meera Shah'),('caregiver','Priya Kumar')]:
   s=secrets.token_hex(16); c.execute('INSERT INTO users(username,name,role,salt,password) VALUES(?,?,?,?,?)',(role,name,role,s,pw_hash('Demo@123',s)))
  for r in [('Lakshmi Rao',76,'A-101','Hypertension, diabetes','Penicillin','Prefers water with medication.'),('Ramesh Iyer',81,'A-102','Hypertension','Aspirin','Requires a verbal reminder.'),('Savitri Menon',74,'A-103','High cholesterol','','Independent with support.'),('Joseph Dsouza',79,'B-201','Diabetes','','Check resident identity before administration.'),('Kamala Devi',83,'B-202','Atrial fibrillation','','Doctor review scheduled.'),('Vijay Kumar',72,'B-203','Hypertension','','Prefers morning rounds.')]: c.execute('INSERT INTO residents(name,age,room,conditions,allergies,notes) VALUES(?,?,?,?,?,?)',r)
  start=(ind.local_date()-timedelta(days=14)).isoformat()
  for r in [(1,'Amlodipine','5 mg',1,'08:00'),(1,'Metformin','500 mg',1,'08:00,20:00'),(2,'Amlodipine','5 mg',1,'08:00'),(3,'Atorvastatin','10 mg',1,'20:00'),(4,'Metformin','500 mg',1,'08:00,20:00'),(5,'Warfarin','2 mg',1,'18:00'),(6,'Lisinopril','5 mg',1,'08:00')]: c.execute('INSERT INTO prescriptions(resident_id,medicine,strength,units,times,instructions,start,approved_by) VALUES(?,?,?,?,?,?,?,?)',(*r,'Follow recorded prescriber instructions.',start,'Dr. Meera Shah'))
  for m,s,b,days,q in [('Amlodipine','5 mg','AM2408',190,64),('Metformin','500 mg','MF8112',150,16),('Atorvastatin','10 mg','AT9031',12,26),('Warfarin','2 mg','WF2304',110,22),('Lisinopril','5 mg','LS9201',200,45),('Paracetamol','500 mg','PC1703',-5,12),('Aspirin','75 mg','AS3305',200,30)]: c.execute('INSERT INTO stock(medicine,strength,batch,expiry,quantity) VALUES(?,?,?,?,?)',(m,s,b,(ind.local_date()+timedelta(days=days)).isoformat(),q))
  for d in range(14,0,-1):
   day=(ind.local_date()-timedelta(days=d)).isoformat(); generate(c,day)
   for x in rows(c,'SELECT d.*,p.resident_id FROM doses d JOIN prescriptions p ON p.id=d.rx_id WHERE day=?',(day,)):
    status='Missed' if (x['resident_id']==2 and d%3==0) or (x['resident_id']==4 and d%7==0) else ('Refused' if x['resident_id']==5 and d==3 else 'Given')
    c.execute('UPDATE doses SET status=?,staff=?,recorded=?,note=? WHERE id=?',(status,'Demo caregiver',day+'T'+x['at']+':00','Illustrative historical record',x['id']))
  c.execute("UPDATE residents SET allergy_status=CASE WHEN allergies!='' THEN 'Recorded' ELSE 'Unknown' END"); generate(c,today()); fr.seed(c); co.baseline(c); co.seed_demo(c); audit(c,'System','Demo initialized','Synthetic residents, prescriptions, stock and 14 days of history. Opening stock is current, not historical.')
def generate(c,day):
 for p in rows(c,'SELECT * FROM prescriptions WHERE active=1 AND start<=?',(day,)):
  for t in p['times'].split(','): c.execute('INSERT OR IGNORE INTO doses(rx_id,day,at) VALUES(?,?,?)',(p['id'],day,t))
def catchup(c):
 last=c.execute('SELECT max(day) FROM doses WHERE day<=?',(today(),)).fetchone()[0]; start=date.fromisoformat(last) if last else ind.local_date(); start=max(start,ind.local_date()-timedelta(days=90))
 while start<=ind.local_date(): generate(c,start.isoformat()); start+=timedelta(days=1)
def dose_rows(c,where='',args=()):
 return rows(c,'''SELECT d.*,p.medicine,p.strength,p.units,p.instructions,p.active,p.form,p.route,p.review_state,r.id resident_id,r.name resident,r.room,r.allergies FROM doses d JOIN prescriptions p ON d.rx_id=p.id JOIN residents r ON r.id=p.resident_id'''+(' WHERE '+where if where else '')+' ORDER BY day DESC,at,resident',args)
def overdue(d): return d['status']=='Pending' and (d['day']+'T'+d['at']) < ind.local_now().strftime('%Y-%m-%dT%H:%M')
def norm(x): return ' '.join(x.strip().lower().split())
def check(c,rid,medicine):
 r=one(c,'SELECT * FROM residents WHERE id=?',(rid,)); require(r,'Resident not found'); demo=not ops.pilot(c); proposed=dc.alias_ingredients(c,medicine,demo); alerts=[]
 allergies=set().union(*(dc.alias_ingredients(c,a,demo) for a in re.split('[,;]',r['allergies'] or '') if a.strip()))
 active=set().union(*(dc.alias_ingredients(c,p['medicine'],demo) for p in rows(c,'SELECT medicine FROM prescriptions WHERE resident_id=? AND active=1',(rid,))))
 if proposed & allergies: alerts.append({'type':'Allergy','message':'Recorded allergy matches medicine or mapped ingredient: '+medicine,'source':''})
 if proposed & active: alerts.append({'type':'Duplicate','message':'An active prescription already uses this ingredient or mapped brand.','source':''})
 for a,b,msg,src in RULES:
  if (a in proposed and b in active) or (b in proposed and a in active): alerts.append({'type':'Interaction','message':a.title()+' + '+b.title()+': '+msg,'source':src})
 for m in proposed:
  for item in ops.extra_check(c,rid,m,active,allergies):
   if item not in alerts: alerts.append(item)
 return alerts
def forecasts(c):
 stocks=rows(c,'SELECT * FROM stock WHERE quarantined=0 ORDER BY expiry'); ps=rows(c,'SELECT * FROM prescriptions WHERE active=1 AND start<=?',(today(),)); groups={}; pilot=ops.pilot(c); date_today=today()
 def key(x): return (x['medicine'],x['strength'],x['form'].lower() if pilot else '')
 for x in stocks:
  g=groups.setdefault(key(x),[[],0]);
  if x['expiry']>=date_today: g[0].append(x)
 for x in ps: groups.setdefault(key(x),[[],0])[1]+=x['units']*len(x['times'].split(','))
 result=[]
 for (m,s,form),(batches,rate) in sorted(groups.items()):
  usable=sum(x['quantity'] for x in batches); days=None; wasted=0
  if rate:
   # simulate daily demand, consuming earliest-expiring units; discard expired stock
   inv=[dict(x) for x in batches]; maxdays=min(usable//rate+1, 3660)
   for day in range(maxdays):
    dt=(ind.local_date()+timedelta(days=day)).isoformat(); need=rate
    for b in inv:
     if b['expiry']<dt: wasted+=b['quantity']; b['quantity']=0; continue
     take=min(need,b['quantity']); b['quantity']-=take; need-=take
    if need: days=day; break
  # Project uncovered units for the next 14 days, including expiry losses.
  # This is a planning estimate, not a purchase order or clinical instruction.
  shortage=0
  if rate and days is not None and days<=7:
   planning=[dict(x) for x in batches]
   for offset in range(14):
    dt=(ind.local_date()+timedelta(days=offset)).isoformat(); need=rate
    for b in planning:
     if b['expiry']<dt: b['quantity']=0; continue
     take=min(need,b['quantity']); b['quantity']-=take; need-=take
     if not need: break
    shortage+=need
  result.append({'medicine':m,'strength':s,'form':form,'usable':usable,'rate':rate,'days':days,'wasted':wasted,'restock':shortage})
 return result
def summaries(c,days=7):
 start=(ind.local_date()-timedelta(days=days-1)).isoformat(); end=today(); cutoff=ind.local_now().strftime('%Y-%m-%dT%H:%M'); out=[]; counts_by={}
 for x in c.execute("""SELECT p.resident_id,d.status,count(*) n FROM doses d JOIN prescriptions p ON p.id=d.rx_id WHERE d.day BETWEEN ? AND ? AND (d.status IN ('Given','Missed','Refused') OR (d.status='Pending' AND (d.day<? OR (d.day=? AND d.at<?)))) GROUP BY p.resident_id,d.status""",(start,end,end,end,cutoff[11:])):
  counts_by.setdefault(x['resident_id'],{})[x['status']]=x['n']
 for r in rows(c,'SELECT * FROM residents ORDER BY name'):
  counts={s:counts_by.get(r['id'],{}).get(s,0) for s in ['Given','Missed','Refused','Pending']}; total=sum(counts.values()); gaps=counts['Missed']+counts['Refused']+counts['Pending']; score=round(100*gaps/total) if total else None; level='No data' if score is None else 'High' if score>=25 else 'Watch' if score>=10 else 'Low'; adherence=round(100*counts['Given']/total) if total else None
  narrative=f"{r['name']} has {counts['Given']} of {total} elapsed/recorded doses documented as given over {days} days. {counts['Missed']} missed, {counts['Refused']} refused, and {counts['Pending']} overdue without documentation. " + ('Review administration records and discuss barriers with the care team.' if gaps else 'No gaps recorded in this period.' if total else 'Not enough history to assess.'); out.append({'id':r['id'],'name':r['name'],'room':r['room'],'total':total,'counts':counts,'score':score,'level':level,'adherence':adherence,'narrative':narrative})
 return out
def state(c):
 catchup(c); ds=dose_rows(c)
 for d in ds: d['overdue']=overdue(d)
 return {'today':today(),'now':now(),'residents':rows(c,'SELECT * FROM residents ORDER BY name'),'prescriptions':rows(c,'SELECT p.*,r.name resident FROM prescriptions p JOIN residents r ON p.resident_id=r.id ORDER BY p.id DESC'),'stock':rows(c,'SELECT * FROM stock ORDER BY expiry'),'doses':ds,'forecasts':forecasts(c),'summaries':summaries(c),'audit':rows(c,'SELECT * FROM audit ORDER BY id DESC LIMIT 200'),'catalog':CATALOG,'drug_stats':dc.stats(c),'drug_references':dc.references(c),'ocr':bool(ocr_path())}
def require(ok,msg):
 if not ok: raise ValueError(msg)
def field(b,k,maxlen=150,optional=False):
 x=str(b.get(k,'')).strip(); require((optional or x) and len(x)<=maxlen,f'Invalid {k}'); return x
def integer(b,k,lo,hi):
 try: v=int(b.get(k,''))
 except: raise ValueError(f'Invalid {k}')
 require(lo<=v<=hi,f'{k} must be {lo}–{hi}'); return v
def med(b):
 m=field(b,'medicine'); return next((x for x in CATALOG if norm(x)==norm(m)),m.title())
def strength(b): return norm(field(b,'strength'))
def iso(b,k): return date.fromisoformat(field(b,k)).isoformat()
def ocr_path():
 return os.environ.get('TESSERACT_CMD') or shutil.which('tesseract') or next((str(p) for p in [Path('C:/Program Files/Tesseract-OCR/tesseract.exe'),Path('C:/Program Files (x86)/Tesseract-OCR/tesseract.exe')] if p.exists()),None)
def extract(text):
 return ls.extract_fields(text,CATALOG)
def scan(b):
 if 'image' in b or 'images' in b:
  return ls.scan_images(b,ocr_path(),extract)
 text=field(b,'text',12000); result=extract(ls.parse_text(text)); result['text']=text; result['conflicts']=result.get('field_conflicts',{}); return result
def chat(c,q):
 from multilingual_chat import answer
 return answer(c,q)['answer']
def a_allergy_known(c,rid):
 return one(c,'SELECT allergy_status FROM residents WHERE id=?',(rid,))['allergy_status']!='Unknown'
def mutate(c,user,path,b):
 role=user['role']; actor=user['username']; require(role!='family' or path=='/password','Family accounts are read-only'); result=ind.action(c,user,path,b)
 if result is not None: return result
 result=co.action(c,user,path,b)
 if result is not None: return result
 result=ops.action(c,user,path,b)
 if result is not None: return result
 allowed=lambda *roles: require(role in roles,'Your role cannot perform this action')
 if path=='/resident':
  allowed('admin'); vals=(field(b,'name'),integer(b,'age',18,120),field(b,'room',30),field(b,'conditions',500,True),field(b,'allergies',500,True),field(b,'notes',1000,True)); rid=b.get('id')
  if rid: require(one(c,'SELECT id FROM residents WHERE id=?',(rid,)),'Resident not found'); c.execute('UPDATE residents SET name=?,age=?,room=?,conditions=?,allergies=?,notes=? WHERE id=?',(*vals,rid))
  else: c.execute('INSERT INTO residents(name,age,room,conditions,allergies,notes) VALUES(?,?,?,?,?,?)',vals)
  allergy_status=field(b,'allergy_status',30,True) or ('Recorded' if vals[4] else 'Unknown'); require(allergy_status in ('Recorded','None known','Unknown'),'Invalid allergy status'); require((allergy_status=='Recorded' and bool(vals[4])) or (allergy_status!='Recorded' and not vals[4]),'Allergy status and recorded allergies must agree'); c.execute('UPDATE residents SET allergy_status=? WHERE id=?',(allergy_status,rid or c.execute('SELECT last_insert_rowid()').fetchone()[0])); audit(c,actor,'Resident saved',vals[0]); return {'message':'Resident saved'}
 if path=='/check':
  allowed('admin','doctor','caregiver'); return {'alerts':check(c,integer(b,'resident_id',1,10**9),med(b))}
 if path=='/prescription':
  allowed('doctor'); ref=dc.reference(c,b,ops.pilot(c)); rid=integer(b,'resident_id',1,10**9); m=med(b); alerts=check(c,rid,m); require(not any(a['type'] in ('Allergy','Duplicate') for a in alerts),'Prescription blocked: recorded allergy or duplicate ingredient.'); require(not alerts or b.get('ack') is True,'Interaction warning: review and acknowledge before recording.'); times=sorted(set(t.strip() for t in field(b,'times',80).split(','))); require(all(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',t) for t in times),'Enter times as HH:MM, comma-separated.'); start=iso(b,'start'); require(start>=today(),'Start date cannot be in the past.'); pilot=ops.pilot(c); route=field(b,'route',80,pilot is False); form=field(b,'form',80,pilot is False); instructions=field(b,'instructions',500,not pilot); require(not pilot or (route.lower()=='oral' and form.lower() in ('tablet','capsule')),'Pilot supports scheduled whole oral tablets/capsules only'); require(not pilot or (b.get('reviewed') in (True,'on') and a_allergy_known(c,rid)), 'Confirm clinical reference review and record allergy status'); c.execute('INSERT INTO prescriptions(resident_id,medicine,strength,units,times,instructions,start,approved_by,active,review_state,route,form) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(rid,m,strength(b),integer(b,'units',1,50),','.join(times),instructions,start,actor,0 if pilot else 1,'Pending' if pilot else 'Approved',route,form)); dc.record_reference(c,'prescription',c.execute('SELECT last_insert_rowid()').fetchone()[0],ref,actor); generate(c,today()); audit(c,actor,'Prescription recorded',f'Resident {rid}: {m}'+(' (interaction acknowledged)' if alerts else '')); return {'message':'Queued for independent doctor review' if pilot else 'Prescription recorded'}
 if path=='/stop':
  allowed('doctor'); rid=integer(b,'id',1,10**9); p=one(c,'SELECT * FROM prescriptions WHERE id=? AND active=1',(rid,)); require(p,'Active prescription not found'); c.execute('UPDATE prescriptions SET active=0 WHERE id=?',(rid,)); c.execute("UPDATE doses SET status='Cancelled',staff=?,recorded=?,note='Prescription discontinued' WHERE rx_id=? AND status='Pending' AND (day || 'T' || at)>=?",(actor,now(),rid,ind.local_now().strftime('%Y-%m-%dT%H:%M'))); audit(c,actor,'Prescription discontinued',p['medicine']); return {'message':'Prescription discontinued'}
 if path=='/stock':
  allowed('admin','caregiver'); ref=dc.reference(c,b,ops.pilot(c)); m=med(b); s=strength(b); batch=field(b,'batch',50).upper(); expiry=iso(b,'expiry'); quantity=integer(b,'quantity',1,100000); barcode=field(b,'barcode',100,True); form=field(b,'form',40,True).lower(); require(not ops.pilot(c) or form in ('tablet','capsule'),'Select tablet or capsule dosage form'); require(not ops.pilot(c) or (b.get('verified') in (True,'on') and expiry>=today()),'Verify packaging and receive only unexpired stock'); existing=one(c,'SELECT * FROM stock WHERE medicine=? AND strength=? AND batch=?',(m,s,batch)); require(not existing or not ops.pilot(c) or existing['form']==form,'Dosage form differs from existing batch'); require(not existing or not existing['quarantined'],'Cannot receive into a quarantined batch'); require(not existing or not barcode or not existing['barcode'] or existing['barcode']==barcode,'Barcode differs from existing batch'); require(not existing or existing['expiry']==expiry,'This batch already has a different expiry date.'); require(not existing or existing['quantity']+quantity<=100000,'Batch quantity exceeds limit.'); c.execute('INSERT INTO stock(medicine,strength,batch,expiry,quantity) VALUES(?,?,?,?,?) ON CONFLICT(medicine,strength,batch) DO UPDATE SET quantity=quantity+excluded.quantity',(m,s,batch,expiry,quantity))
  if form: c.execute('UPDATE stock SET form=? WHERE medicine=? AND strength=? AND batch=?',(form,m,s,batch))
  if barcode: c.execute('UPDATE stock SET barcode=? WHERE medicine=? AND strength=? AND batch=?',(barcode,m,s,batch))
  dc.record_reference(c,'stock',one(c,'SELECT id FROM stock WHERE medicine=? AND strength=? AND batch=?',(m,s,batch))['id'],ref,actor)
  audit(c,actor,'Stock received',f'{m} {s}, {batch}, +{quantity} units'); return {'message':'Stock saved'}
 if path=='/dose':
  allowed('caregiver','admin'); did=integer(b,'id',1,10**9); d=one(c,'SELECT d.*,p.medicine,p.strength,p.units,p.active,p.review_state,p.form,p.route,r.allergies,r.allergy_status,r.id resident_id FROM doses d JOIN prescriptions p ON p.id=d.rx_id JOIN residents r ON r.id=p.resident_id WHERE d.id=?',(did,)); require(d and d['status']=='Pending','Dose already recorded or not found.'); require(b.get('confirmed') in (True,'on'),'Confirm resident and outcome.'); status=field(b,'status'); require(status in ('Given','Missed','Refused'),'Invalid status'); note=field(b,'note',500,True); require(note or status=='Given','Add a reason for missed or refused doses.'); require(d['day']<=today(),'Future-day doses cannot be logged.'); require(status!='Given' or d['day']==today(),'Do not record historical doses as given in this demo.'); require((d['day']+'T'+d['at'])<=ind.local_now().strftime('%Y-%m-%dT%H:%M') or note,'Add a note when documenting before scheduled time.');
  if status=='Given':
   require(d['active'],'Prescription is no longer active'); pilot=ops.pilot(c)
   if pilot:
    require(d['review_state']=='Approved' and d['allergy_status']!='Unknown','Prescription approval and verified allergy status required'); require(field(b,'resident_code',50).upper()=='CB-'+str(d['resident_id']),'Resident identifier does not match'); require(b.get('verified_package') in (True,'on'),'Verify medicine package, route, strength and dose'); require(not any(x['type']=='Allergy' for x in check(c,d['resident_id'],d['medicine'])),'Allergy screening match; seek clinician review'); require((d['day']+'T'+d['at'])<=ind.local_now().strftime('%Y-%m-%dT%H:%M'),'Early administration is not supported in pilot mode');
   require(norm(d['medicine']) not in [norm(a) for a in re.split('[,;]',d['allergies'] or '')],'Recorded allergy match; contact the doctor.'); batches=rows(c,'SELECT * FROM stock WHERE medicine=? AND strength=? AND expiry>=? AND quantity>0 AND quarantined=0 ORDER BY expiry,id',(d['medicine'],d['strength'],today())); 
   if pilot:
    chosen=integer(b,'stock_id',1,10**9); batches=[x for x in batches if x['id']==chosen and x['form'].lower()==d['form'].lower()]; require(batches,'Selected batch does not match or is unavailable'); require(field(b,'batch_confirm',100).upper()==batches[0]['batch'],'Physical batch number does not match'); require(not batches[0]['barcode'] or field(b,'barcode',100)==batches[0]['barcode'],'Package barcode does not match');
   require(sum(x['quantity'] for x in batches)>=d['units'],'Not enough unexpired matching stock.'); need=d['units']
   for x in batches:
    take=min(need,x['quantity']); c.execute('UPDATE stock SET quantity=quantity-? WHERE id=?',(take,x['id'])); c.execute('INSERT INTO movements(dose_id,stock_id,units) VALUES(?,?,?)',(did,x['id'],take)); need-=take
    if not need: break
  c.execute('UPDATE doses SET status=?,staff=?,recorded=?,note=? WHERE id=?',(status,actor,now(),note,did)); audit(c,actor,'Dose '+status,f"#{did} {d['medicine']} {note}"); return {'message':'Dose recorded'+(' and stock updated' if status=='Given' else '')}
 if path=='/scan':
  allowed('admin','caregiver'); result=scan(b); result['candidates']=dc.advanced_suggestions(c,result); return result
 if path=='/chat':
  from multilingual_chat import answer
  return answer(c,field(b,'question',500),field(b,'language',10,True) or 'en',b.get('bilingual') is True)
 if path=='/password':
  old=field(b,'old',128); new=field(b,'new',128); require(len(new)>=(14 if ops.pilot(c) else 10) and new!=old,'Choose a different password (14+ characters in pilot).'); r=one(c,'SELECT * FROM users WHERE username=?',(user['username'],)); require(hmac.compare_digest(pw_hash(old,r['salt']),r['password']),'Current password is incorrect.'); salt=secrets.token_hex(16); c.execute('UPDATE users SET salt=?,password=?,must_change=0 WHERE id=?',(salt,pw_hash(new,salt),r['id'])); ops.invalidate(user['username']); audit(c,actor,'Password changed',user['username']); return {'message':'Password updated'}
 raise ValueError('Unknown operation')
class Handler(BaseHTTPRequestHandler):
 def log_message(self,fmt,*args): pass
 def send(self,data,status=200,ctype='application/json; charset=utf-8',headers=None):
  raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode() if isinstance(data,(dict,list)) else data if isinstance(data,bytes) else data.encode()
  # Avoid compression of authenticated sensitive responses on HTTPS (compression side-channel risk).
  # Static assets contain no patient data; cache remains no-store for safe upgrade behaviour.
  accepted={v.split(';')[0].strip().lower():v for v in self.headers.get('Accept-Encoding','').split(',')}
  gz=accepted.get('gzip',''); quality=re.search(r';\s*q\s*=\s*([0-9]+(?:\.[0-9]+)?)',gz)
  compressed=bool(gz and (not quality or float(quality.group(1))>0) and len(raw)>1024 and urlparse(self.path).path in ('/','/app.js','/style.css','/community.js','/india.js','/i18n.js','/camera.js','/offline.html'))
  if compressed: raw=gzip.compress(raw,compresslevel=5)
  self.send_response(status); self.send_header('Vary','Accept-Encoding');
  if compressed: self.send_header('Content-Encoding','gzip')
  self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
  for k,v in (headers or {}).items(): self.send_header(k,v)
  self.end_headers(); self.wfile.write(raw)
 def token(self): return next((x.strip().split('=',1)[1] for x in self.headers.get('Cookie','').split(';') if x.strip().startswith('cb_session=')),'')
 def session(self):
  s=SESSIONS.get(self.token()); return s if s and s['expires']>time.time() else None
 def do_GET(self):
  path=urlparse(self.path).path
  if path=='/health':
   try:
    with conn() as c: c.execute('SELECT 1').fetchone()
    return self.send({'status':'ok'})
   except sqlite3.Error: return self.send({'status':'unavailable'},503)
  if path in ('/','/app.js','/style.css','/sample-label.png','/community.js','/india.js','/i18n.js','/camera.js','/manifest.webmanifest','/sw.js','/offline.html','/icon-192.png','/icon-512.png'):
   file=ROOT/'static'/({'/':'index.html'}.get(path,path[1:])); return self.send(file.read_bytes(),ctype={'/':'text/html; charset=utf-8','/app.js':'text/javascript; charset=utf-8','/style.css':'text/css; charset=utf-8','/sample-label.png':'image/png','/community.js':'text/javascript; charset=utf-8','/india.js':'text/javascript; charset=utf-8','/i18n.js':'text/javascript; charset=utf-8','/camera.js':'text/javascript; charset=utf-8','/manifest.webmanifest':'application/manifest+json','/sw.js':'text/javascript; charset=utf-8','/offline.html':'text/html; charset=utf-8','/icon-192.png':'image/png','/icon-512.png':'image/png'}[path])
  if path=='/api/me':
   s=self.session(); return self.send({'user':s['user'],'csrf':s['csrf'],'mode':os.getenv('CAREBRIDGE_MODE','demo')} if s else {'user':None,'mode':os.getenv('CAREBRIDGE_MODE','demo')})
  s=self.session()
  if not s: return self.send({'error':'Sign in first'},401)
  if s['user']['role']=='family' and path not in ('/api/state','/api/report'):
   return self.send({'error':'Family access is restricted to authorized resident reports'},403)
  if path=='/api/due-alerts':
   with LOCK,conn() as c:
    if s['user']['role'] not in ('admin','doctor','caregiver') or one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change']: return self.send({'error':'Staff access required'},403)
    catchup(c); cutoff=ind.local_now().strftime('%Y-%m-%dT%H:%M'); ds=dose_rows(c,"d.status='Pending' AND (d.day<? OR (d.day=? AND d.at<=?))",(today(),today(),cutoff[11:]));
    for d in ds: d['overdue']=overdue(d)
    count=c.execute("SELECT count(*) FROM alerts_work WHERE closed='' AND acknowledged=''").fetchone()[0]
    # Include due records not yet processed by the one-minute notification worker.
    count+=c.execute("SELECT count(*) FROM doses d WHERE d.status='Pending' AND (d.day<? OR (d.day=? AND d.at<=?)) AND NOT EXISTS (SELECT 1 FROM alerts_work w WHERE w.key='dose:'||d.id AND w.closed='')",(today(),today(),cutoff[11:])).fetchone()[0]
    return self.send({'now':now(),'today':today(),'due':ds,'unacknowledged':count})
  if path=='/api/report':
   try:
    with LOCK,conn() as c:
     if one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change'] or s['user']['role'] not in ('admin','doctor','family'): return self.send({'error':'Export not allowed'},403)
     q=parse_qs(urlparse(self.path).query); fmt=q.get('format',['pdf'])[0]; require(fmt in ('pdf','xlsx','html'),'Invalid report format')
     if s['user']['role']=='family' and (q.get('resident',['all'])[0]=='all' or not q.get('resident',[''])[0].isdigit() or int(q['resident'][0]) not in fr.scope(c,s['user'])): return self.send({'error':'Resident report not authorized'},403)
     data=fr.report_data(c,s['user'],q); audit(c,s['user']['username'],'Report download',fmt+' · '+q.get('resident',['all'])[0]); c.commit()
    if fmt in ('pdf','html') and len(data['detail'])>5000: return self.send({'error':'PDF limit is 5,000 dose records; choose a shorter range or Excel'},400)
    raw=fr.pdf(data) if fmt=='pdf' else fr.printable(data) if fmt=='html' else fr.xlsx(data)
    # Recheck access after potentially lengthy rendering, including session revocation.
    with LOCK,conn() as c:
     if self.session() is not s or (s['user']['role']=='family' and int(q['resident'][0]) not in fr.scope(c,s['user'])): return self.send({'error':'Access revoked'},403)
    if fmt=='html': return self.send(raw,ctype='text/html; charset=utf-8')
    return self.send(raw,ctype='application/pdf' if fmt=='pdf' else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename=carebridge-report.'+fmt})
   except (ValueError,TypeError,KeyError) as e: return self.send({'error':str(e)},400)
   except ImportError: return self.send({'error':'Install report dependencies using setup.bat'},503)
   except Exception as e: print(type(e).__name__,str(e)); return self.send({'error':'Unable to generate report; try a smaller range'},500)
  if path in ('/api/document','/api/resident-qr','/api/audit-verify'):
   try:
    with LOCK,conn() as c:
     if one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change']: return self.send({'error':'Change temporary password first'},403)
     if path=='/api/audit-verify':
      if s['user']['role'] not in ('admin','doctor'): return self.send({'error':'Not allowed'},403)
      return self.send(co.chain_verify(c))
     i=int(parse_qs(urlparse(self.path).query).get('id',['0'])[0])
     if path=='/api/resident-qr': return self.send(co.qr(c,i),ctype='image/png')
     account=one(c,'SELECT enabled,must_change,role FROM users WHERE username=?',(s['user']['username'],))
     if not account or not account['enabled'] or account['must_change'] or account['role']!=s['user']['role'] or account['role'] not in ('admin','doctor','caregiver'): return self.send({'error':'Document access not allowed'},403)
     raw,filename=co.download(c,s['user'],i); c.commit(); return self.send(raw,ctype='application/octet-stream',headers={'Content-Disposition':'attachment; filename=\"'+filename.replace('\"','')+'\"'})
   except Exception as e: return self.send({'error':'Unable to retrieve document or reference; check permissions and configuration'},400)
  if path=='/api/barcode-match':
   with LOCK,conn() as c:
    if s['user']['role'] not in ('admin','caregiver') or one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change']: return self.send({'error':'Stock receiving access required'},403)
    code=parse_qs(urlparse(self.path).query).get('code',[''])[0].strip()
    if not code or len(code)>100: return self.send({'error':'Enter a package barcode'},400)
    return self.send({'items':rows(c,'SELECT medicine,strength,form,batch,expiry,quarantined FROM stock WHERE barcode=? ORDER BY expiry LIMIT 30',(code,))})
  if path=='/api/ocr-languages':
   with LOCK,conn() as c:
    if s['user']['role'] not in ('admin','caregiver') or one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change']: return self.send({'error':'Stock receiving staff access required'},403)
   return self.send({'installed':ls.installed(ocr_path()),'languages':ls.LANGUAGES,'engines':ls.av.capabilities()})
  if path=='/api/drug-status':
   with LOCK,conn() as c:
    if s['user']['role']!='admin' or one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change']: return self.send({'error':'Administrator access required'},403)
    return self.send(dj.status(c))
  if path=='/api/drugs':
   try:
    q=parse_qs(urlparse(self.path).query)
    with LOCK,conn() as c:
     if one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change']: return self.send({'error':'Change temporary password first'},403)
     return self.send(dc.search(c,q.get('q',[''])[0],q.get('offset',[0])[0],q.get('source',['All'])[0]))
   except (ValueError,TypeError): return self.send({'error':'Invalid catalogue query'},400)
  if path=='/api/drug-label':
   try:
    with LOCK,conn() as c:
     if one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change']: return self.send({'error':'Change temporary password first'},403)
     record=dc.by_id(c,parse_qs(urlparse(self.path).query).get('id',[''])[0])
    # No patient data is sent; do not hold clinical database lock on external requests.
    return self.send(dc.label_lookup(record))
   except ValueError as e: return self.send({'error':str(e)},400)
   except Exception: return self.send({'error':'Reference provider unavailable'},503)
  if path=='/api/dose-history':
   try:
    q=parse_qs(urlparse(self.path).query); start=date.fromisoformat(q.get('from',[today()])[0]).isoformat(); end=date.fromisoformat(q.get('to',[today()])[0]).isoformat(); require(start<=end,'Invalid date range'); offset=max(0,min(1000000,int(q.get('offset',['0'])[0]))); limit=max(1,min(200,int(q.get('limit',['100'])[0])))
    with LOCK,conn() as c:
     if one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change']: return self.send({'error':'Change temporary password first'},403)
     catchup(c); data=rows(c,'''SELECT d.*,p.medicine,p.strength,p.units,r.id resident_id,r.name resident,r.room FROM doses d JOIN prescriptions p ON d.rx_id=p.id JOIN residents r ON p.resident_id=r.id WHERE d.day BETWEEN ? AND ? ORDER BY d.day DESC,d.at,r.name,d.id LIMIT ? OFFSET ?''',(start,end,limit+1,offset));
     for d in data: d['overdue']=overdue(d)
     return self.send({'items':data[:limit],'more':len(data)>limit,'offset':offset})
   except (ValueError,TypeError): return self.send({'error':'Invalid date range or pagination'},400)
  if path=='/api/state':
   with LOCK,conn() as c:
    if one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change']: return self.send({'must_change':True,'mode':'pilot' if ops.pilot(c) else 'demo'})
    if s['user']['role']=='family': return self.send(fr.family_state(c,s['user']))
    payload={**state(c),**ops.extras(c,s['user']),**co.extras(c,s['user']),**ind.extras(c)};
    payload['closed_alerts']=rows(c,"SELECT kind,title,detail,closed FROM alerts_work WHERE closed!='' ORDER BY closed DESC LIMIT 100")
    if s['user']['role']=='caregiver': payload['audit']=[]
    if s['user']['role']=='admin': payload['family_access']=rows(c,'SELECT f.*,r.name resident FROM family_access f JOIN residents r ON r.id=f.resident_id ORDER BY f.username,r.name')
    return self.send(payload)
  if path=='/api/export':
   with LOCK,conn() as c:
    if s['user']['role'] not in ('admin','doctor') or one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change']: return self.send({'error':'Export not allowed'},403)
    catchup(c); audit(c,s['user']['username'],'Export','Administration CSV'); ds=dose_rows(c); out=io.StringIO(); w=csv.writer(out); keys=['day','at','resident','room','medicine','strength','units','status','staff','recorded','note']; w.writerow(keys)
    def safe(v): return "'"+v if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')) else v
    for d in ds: w.writerow([safe(d[k]) for k in keys])
    return self.send(out.getvalue().encode('utf-8-sig'),ctype='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename=carebridge-administration.csv'})
  return self.send({'error':'Not found'},404)
 def do_POST(self):
  path=urlparse(self.path).path
  try:
   require(self.headers.get('Content-Type','').split(';')[0]=='application/json','Expected JSON'); n=int(self.headers.get('Content-Length',0)); require(0<n<=9_000_000,'Request too large or empty'); b=json.loads(self.rfile.read(n)); require(isinstance(b,dict),'Invalid request'); origin=self.headers.get('Origin'); require(not origin or urlparse(origin).netloc==self.headers.get('Host'),'Cross-origin request rejected')
   if path=='/api/chat-ai':
    import local_ai
    with LOCK,conn() as c:
     s=self.session()
     if not s: return self.send({'error':'Sign in first'},401)
     if not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),s['csrf']): return self.send({'error':'Invalid security token'},403)
     if s['user']['role'] not in ('admin','doctor','caregiver'): return self.send({'error':'Staff access required'},403)
     account=one(c,'SELECT enabled,must_change,role FROM users WHERE username=?',(s['user']['username'],))
     if not account or not account['enabled'] or account['must_change'] or account['role']!=s['user']['role']: return self.send({'error':'Staff access required'},403)
     if ops.pilot(c): return self.send({'error':'Generative AI is limited to fictional demo workspaces; use Standard mode'},403)
     catchup(c); prepared=local_ai.prepare(c,b,s['user']['role'])
    # Never hold the shared database lock while waiting for local inference.
    result=local_ai.generate(prepared)
    with LOCK,conn() as c:
     account=one(c,'SELECT enabled,must_change,role FROM users WHERE username=?',(s['user']['username'],))
     if self.session() is not s or ops.pilot(c) or not account or not account['enabled'] or account['must_change'] or account['role']!=s['user']['role']: return self.send({'error':'Access revoked during AI request'},403)
     # If a document was removed during inference, discard the in-flight answer.
     if any(not one(c,"SELECT id FROM documents WHERE id=? AND deleted_at=''",(d['id'],)) for d in prepared.get('documents',[])):
      return self.send({'error':'A source document was deleted during this request. Please ask again.'},409)
     return self.send(result)
   if path=='/api/scan':
    with LOCK,conn() as c:
     s=self.session()
     if not s: return self.send({'error':'Sign in first'},401)
     if not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),s['csrf']): return self.send({'error':'Invalid security token'},403)
     require(s['user']['role'] in ('admin','caregiver'),'Your role cannot perform this action')
     require(not one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change'],'Change temporary password first')
    result=scan(b)
    with LOCK,conn() as c:
     require(self.session() is s,'Session ended during scan; sign in again')
     result['candidates']=dc.advanced_suggestions(c,result)
     for code in result.get('codes',[]):
      if len(code['text'])<=100:code['matches']=rows(c,'SELECT medicine,strength,form,batch,expiry FROM stock WHERE barcode=? AND quarantined=0 LIMIT 10',(code['text'],))
     return self.send(result)
   with LOCK,conn() as c:
    if path=='/api/login':
     for tok,session in list(SESSIONS.items()):
      if session['expires']<=time.time(): SESSIONS.pop(tok,None)
     for k,v in list(LOGIN_FAILURES.items()):
      if not any(t>time.time()-900 for t in v): LOGIN_FAILURES.pop(k,None)
     username=str(b.get('username','')).lower()[:40]; key=(self.client_address[0],username); recent=[v for v in LOGIN_FAILURES.get(key,[]) if v>time.time()-900]; require(len(recent)<5,'Too many failed logins; retry in 15 minutes'); r=one(c,'SELECT * FROM users WHERE username=?',(username,)); valid=hmac.compare_digest(pw_hash(str(b.get('password',''))[:256],r['salt'] if r else '00'*16),r['password'] if r else '0'*64);
     if not (r and valid and r['enabled']): LOGIN_FAILURES[key]=recent+[time.time()]; raise ValueError('Incorrect username or password')
     LOGIN_FAILURES.pop(key,None); token=secrets.token_urlsafe(32); user={k:r[k] for k in ('username','name','role')}; csrf=secrets.token_urlsafe(24); duration=1800 if ops.pilot(c) else 43200; SESSIONS[token]={'user':user,'csrf':csrf,'expires':time.time()+duration}; secure='; Secure' if os.getenv('CAREBRIDGE_SECURE_COOKIE')=='1' else ''; audit(c,username,'Login','Successful sign-in'); c.commit(); return self.send({'user':user,'csrf':csrf,'mode':'pilot' if ops.pilot(c) else 'demo'},headers={'Set-Cookie':f'cb_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={duration}'+secure})
    s=self.session()
    if not s: return self.send({'error':'Sign in first'},401)
    if not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),s['csrf']): return self.send({'error':'Invalid security token'},403)
    if path=='/api/logout': SESSIONS.pop(self.token(),None); return self.send({'message':'Signed out'},headers={'Set-Cookie':'cb_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'+('; Secure' if os.getenv('CAREBRIDGE_SECURE_COOKIE')=='1' else '')})
    if path!='/api/password' and one(c,'SELECT must_change FROM users WHERE username=?',(s['user']['username'],))['must_change']: return self.send({'error':'Change temporary password first'},403)
    if s['user']['role']=='family' and path!='/api/password': return self.send({'error':'Family accounts are read-only'},403)
    if path=='/api/family-access':
     if s['user']['role']!='admin': return self.send({'error':'Administrator required'},403)
     result=fr.action(c,s['user'],b); c.commit(); return self.send(result)
    if path in ('/api/drug-sync','/api/drug-auto','/api/drug-import'):
     if s['user']['role']!='admin': return self.send({'error':'Administrator access required'},403)
     result=dj.action(c,s['user'],path,b); c.commit(); return self.send(result)
    catchup(c); before=co.before_stock(c) if path in ('/api/stock','/api/dose') else None; result=mutate(c,s['user'],path.removeprefix('/api'),b)
    if before is not None: co.after_stock(c,before,s['user']['username'],'Stock received' if path=='/api/stock' else 'Dose administration',str(b.get('batch','')) if path=='/api/stock' else 'Dose #'+str(b.get('id','')))
    c.commit(); return self.send(result)
  except (ValueError,KeyError,TypeError,sqlite3.IntegrityError,subprocess.TimeoutExpired) as e: return self.send({'error':str(e) or 'Invalid input'},400)
  except Exception as e: print(type(e).__name__,str(e)); return self.send({'error':'Unexpected server error'},500)
if __name__=='__main__':
 init(); threading.Thread(target=ops.worker,daemon=True).start(); threading.Thread(target=dj.worker,daemon=True).start(); port=int(os.environ.get('CAREBRIDGE_PORT','8000')); print(f'CareBridge is running at http://127.0.0.1:{port} (Ctrl+C to stop)',flush=True); ThreadingHTTPServer((os.getenv('CAREBRIDGE_BIND','127.0.0.1'),port),Handler).serve_forever()
