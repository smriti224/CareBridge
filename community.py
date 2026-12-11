import india as ind
"""Facility workflow extension. No clinical inference or third-party patient-data transfer."""
import base64, hashlib, hmac, io, json, os, re, secrets, time
from datetime import datetime, timedelta
import app as a

SCHEMA='''CREATE TABLE IF NOT EXISTS care_notes(id INTEGER PRIMARY KEY, resident_id INTEGER NOT NULL REFERENCES residents(id), kind TEXT NOT NULL, detail TEXT NOT NULL, observed TEXT NOT NULL, actor TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS observations(id INTEGER PRIMARY KEY, resident_id INTEGER NOT NULL REFERENCES residents(id), kind TEXT NOT NULL, value TEXT NOT NULL, unit TEXT NOT NULL, observed TEXT NOT NULL, note TEXT NOT NULL, actor TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS handovers(id INTEGER PRIMARY KEY, shift TEXT NOT NULL, note TEXT NOT NULL, snapshot TEXT NOT NULL, actor TEXT NOT NULL, created TEXT NOT NULL, received_by TEXT DEFAULT '', received_at TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS reconciliation(id INTEGER PRIMARY KEY, resident_id INTEGER NOT NULL REFERENCES residents(id), source TEXT NOT NULL, list_text TEXT NOT NULL, snapshot TEXT NOT NULL, note TEXT NOT NULL, actor TEXT NOT NULL, created TEXT NOT NULL, reviewed_by TEXT DEFAULT '', reviewed_at TEXT DEFAULT '', resolution TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS stock_ledger(id INTEGER PRIMARY KEY, stock_id INTEGER NOT NULL REFERENCES stock(id), at TEXT NOT NULL, actor TEXT NOT NULL, event TEXT NOT NULL, before_qty INTEGER NOT NULL, after_qty INTEGER NOT NULL, note TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY, resident_id INTEGER NOT NULL REFERENCES residents(id), title TEXT NOT NULL, kind TEXT NOT NULL, filename TEXT NOT NULL, payload BLOB NOT NULL, sha256 TEXT NOT NULL, actor TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS appointments(id INTEGER PRIMARY KEY, resident_id INTEGER NOT NULL REFERENCES residents(id), scheduled TEXT NOT NULL, provider TEXT NOT NULL, purpose TEXT NOT NULL, actor TEXT NOT NULL, created TEXT NOT NULL, status TEXT DEFAULT 'Scheduled', outcome TEXT DEFAULT '', resolved_by TEXT DEFAULT '', resolved_at TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS audit_chain(audit_id INTEGER PRIMARY KEY REFERENCES audit(id), digest TEXT NOT NULL);
'''
def digest(row,prev):
 return hashlib.sha256((prev+'\n'+json.dumps([row[k] for k in ('id','at','actor','action','detail')],ensure_ascii=False,separators=(',',':'))).encode()).hexdigest()
def chain_append(c):
 r=a.one(c,'SELECT audit_id,digest FROM audit_chain ORDER BY audit_id DESC LIMIT 1'); last=r['audit_id'] if r else 0; prev=r['digest'] if r else '0'*64
 for row in a.rows(c,'SELECT * FROM audit WHERE id>? ORDER BY id',(last,)):
  prev=digest(row,prev); c.execute('INSERT INTO audit_chain VALUES(?,?)',(row['id'],prev))
def chain_verify(c):
 prev='0'*64; count=0
 for row in a.rows(c,'SELECT a.*,h.digest FROM audit a LEFT JOIN audit_chain h ON h.audit_id=a.id ORDER BY a.id'):
  expected=digest(row,prev)
  if not row['digest'] or not hmac.compare_digest(expected,row['digest']): return {'valid':False,'checked':count,'first_invalid':row['id']}
  prev=expected; count+=1
 if c.execute('SELECT count(*) FROM audit_chain').fetchone()[0]!=count: return {'valid':False,'checked':count}
 return {'valid':True,'checked':count,'head':prev}
def migrate(c):
 c.executescript(SCHEMA)
 if 'deleted_at' not in {r[1] for r in c.execute("PRAGMA table_info(documents)")}:
  c.execute("ALTER TABLE documents ADD COLUMN deleted_at TEXT NOT NULL DEFAULT ''")
 for col in ('emergency_name','emergency_phone','emergency_notes'):
  if col not in {r[1] for r in c.execute('PRAGMA table_info(residents)')}: c.execute(f"ALTER TABLE residents ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
 # Baseline stock quantities, including older installations; no invented history.
 baseline(c); chain_append(c)
def baseline(c):
 c.execute("INSERT INTO stock_ledger(stock_id,at,actor,event,before_qty,after_qty,note) SELECT id,?,'System','Opening balance',0,quantity,'Balance at ledger initialization; prior movements not reconstructed' FROM stock WHERE id NOT IN (SELECT stock_id FROM stock_ledger)",(a.now(),))
def before_stock(c): return {r['id']:r['quantity'] for r in a.rows(c,'SELECT id,quantity FROM stock')}
def after_stock(c,before,actor,event,note):
 for r in a.rows(c,'SELECT id,quantity FROM stock'):
  old=before.get(r['id'],0)
  if r['id'] not in before or old!=r['quantity']:
   c.execute('INSERT INTO stock_ledger(stock_id,at,actor,event,before_qty,after_qty,note) VALUES(?,?,?,?,?,?,?)',(r['id'],a.now(),actor,event,old,r['quantity'],note))
def extras(c,user):
 return {'care_notes':a.rows(c,'SELECT n.*,r.name resident FROM care_notes n JOIN residents r ON r.id=n.resident_id ORDER BY n.observed DESC,n.id DESC LIMIT 500'), 'observations':a.rows(c,'SELECT n.*,r.name resident FROM observations n JOIN residents r ON r.id=n.resident_id ORDER BY n.observed DESC,n.id DESC LIMIT 1000'), 'handovers':a.rows(c,'SELECT * FROM handovers ORDER BY id DESC LIMIT 100'), 'reconciliations':a.rows(c,'SELECT n.*,r.name resident FROM reconciliation n JOIN residents r ON r.id=n.resident_id ORDER BY n.id DESC LIMIT 200'), 'stock_ledger':a.rows(c,'SELECT l.*,s.medicine,s.strength,s.batch FROM stock_ledger l JOIN stock s ON s.id=l.stock_id ORDER BY l.id DESC LIMIT 1000'), 'documents':a.rows(c,'SELECT d.id,d.resident_id,d.title,d.kind,d.filename,d.actor,d.created,r.name resident FROM documents d JOIN residents r ON r.id=d.resident_id WHERE d.deleted_at=\'\' ORDER BY d.id DESC LIMIT 500'), 'appointments':a.rows(c,'SELECT n.*,r.name resident FROM appointments n JOIN residents r ON r.id=n.resident_id ORDER BY n.scheduled DESC LIMIT 500'), 'document_configured':bool(os.getenv('CAREBRIDGE_DOCUMENT_KEY')), 'audit_chain':chain_verify(c) if user['role'] in ('admin','doctor') else None}
def rid(c,b):
 i=a.integer(b,'resident_id',1,10**9); a.require(a.one(c,'SELECT id FROM residents WHERE id=?',(i,)),'Resident not found'); return i
def stamp(b,k,allow_future=False):
 try: t=datetime.fromisoformat(a.field(b,k,32)); a.require(t.tzinfo is None,'Use local facility time'); a.require(t.year>=2000,'Invalid year'); a.require(allow_future or t<=ind.local_now()+timedelta(minutes=1),'Observation cannot be in the future'); return t.isoformat(timespec='minutes')
 except (TypeError,ValueError): raise ValueError('Enter valid local date and time')
def pick(b,k,options):
 v=a.field(b,k,80); a.require(v in options,'Invalid '+k); return v
def doc_cipher():
 try:
  from cryptography.fernet import Fernet
  return Fernet(os.environ['CAREBRIDGE_DOCUMENT_KEY'].encode())
 except (ImportError,KeyError,ValueError): raise ValueError('Encrypted documents require cryptography and a valid CAREBRIDGE_DOCUMENT_KEY')
def action(c,u,path,b):
 actor=u['username']; role=u['role']; allowed=lambda *roles:a.require(role in roles,'Your role cannot perform this action')
 if path=='/emergency':
  allowed('admin'); i=rid(c,b); c.execute('UPDATE residents SET emergency_name=?,emergency_phone=?,emergency_notes=? WHERE id=?',(a.field(b,'name',100,True),a.field(b,'phone',40,True),a.field(b,'notes',500,True),i)); msg='Emergency contact saved'
 elif path=='/care_note':
  i=rid(c,b); kind=pick(b,'kind',('Daily care','Adverse event','Fall / injury','Hospital visit','Other')); c.execute('INSERT INTO care_notes(resident_id,kind,detail,observed,actor,created) VALUES(?,?,?,?,?,?)',(i,kind,a.field(b,'detail',2000),stamp(b,'observed'),actor,a.now())); msg='Care note saved'
 elif path=='/observation':
  i=rid(c,b); kind=pick(b,'kind',('Blood pressure','Blood glucose','Temperature','Oxygen saturation','Pulse','Weight')); raw=a.field(b,'value',40); unit={'Blood pressure':'mmHg','Blood glucose':'mg/dL','Temperature':'°C','Oxygen saturation':'%','Pulse':'bpm','Weight':'kg'}[kind];
  # Validate format/physical bounds, never diagnose or imply a normal result.
  if kind=='Blood pressure':
   a.require(bool(re.fullmatch(r'\d{1,3}/\d{1,3}',raw)),'Enter systolic/diastolic, e.g. 120/80'); x,y=map(int,raw.split('/')); a.require(0<y<=x<=400,'Check measurement entry')
  else:
   try: x=float(raw)
   except ValueError: raise ValueError('Enter a numeric measurement')
   a.require(0<x<=({'Blood glucose':2000,'Temperature':60,'Oxygen saturation':100,'Pulse':400,'Weight':500}[kind]),'Check measurement entry')
  c.execute('INSERT INTO observations(resident_id,kind,value,unit,observed,note,actor,created) VALUES(?,?,?,?,?,?,?,?)',(i,kind,raw,unit,stamp(b,'observed'),a.field(b,'note',500,True),actor,a.now())); msg='Observation saved'
 elif path=='/handover':
  allowed('admin','caregiver'); shift=pick(b,'shift',('Morning','Afternoon','Night','Other')); ds=[d for d in a.dose_rows(c) if d['status']=='Pending' and d['day']<=a.today()]; snapshot={'pending_today':sum(d['day']==a.today() for d in ds),'overdue':sum(a.overdue(d) for d in ds),'overdue_items':[{'resident':d['resident'],'medicine':d['medicine'],'day':d['day'],'at':d['at']} for d in ds if a.overdue(d)][:100],'open_incidents':c.execute("SELECT count(*) FROM incidents WHERE status='Open'").fetchone()[0],'low_stock':[{'medicine':f['medicine'],'strength':f['strength'],'days':f['days']} for f in a.forecasts(c) if f['days'] is not None and f['days']<=7]}; c.execute('INSERT INTO handovers(shift,note,snapshot,actor,created) VALUES(?,?,?,?,?)',(shift,a.field(b,'note',2000),json.dumps(snapshot,ensure_ascii=False),actor,a.now())); msg='Shift handover recorded'
 elif path=='/handover_receive':
  allowed('admin','caregiver'); i=a.integer(b,'id',1,10**9); r=a.one(c,'SELECT * FROM handovers WHERE id=?',(i,)); a.require(r and not r['received_by'] and r['actor']!=actor,'Handover must be acknowledged by another staff member and only once'); c.execute('UPDATE handovers SET received_by=?,received_at=? WHERE id=?',(actor,a.now(),i)); msg='Handover acknowledged'
 elif path=='/reconcile':
  allowed('admin','doctor','caregiver'); i=rid(c,b); snapshot=a.rows(c,'SELECT id,medicine,strength,units,times,instructions,form,route,review_state FROM prescriptions WHERE resident_id=? AND active=1 ORDER BY id',(i,)); c.execute('INSERT INTO reconciliation(resident_id,source,list_text,snapshot,note,actor,created) VALUES(?,?,?,?,?,?,?)',(i,a.field(b,'source',200),a.field(b,'list_text',4000),json.dumps(snapshot,ensure_ascii=False),a.field(b,'note',2000,True),actor,a.now())); msg='Medication reconciliation opened'
 elif path=='/reconcile_review':
  allowed('doctor'); i=a.integer(b,'id',1,10**9); r=a.one(c,'SELECT * FROM reconciliation WHERE id=?',(i,)); a.require(r and not r['reviewed_by'],'Review already completed or not found'); a.require(b.get('verified') in (True,'on'),'Confirm source and discrepancies reviewed'); c.execute('UPDATE reconciliation SET reviewed_by=?,reviewed_at=?,resolution=? WHERE id=?',(actor,a.now(),a.field(b,'resolution',2000),i)); msg='Reconciliation reviewed; prescriptions unchanged'
 elif path=='/stock_count':
  allowed('admin'); i=a.integer(b,'stock_id',1,10**9); r=a.one(c,'SELECT * FROM stock WHERE id=?',(i,)); a.require(r,'Stock not found'); expected=a.integer(b,'expected',0,100000); a.require(expected==r['quantity'],'Stock changed; refresh and recount'); q=a.integer(b,'count',0,100000); note=a.field(b,'note',500); a.require(b.get('verified') in (True,'on'),'Confirm physical count'); c.execute('UPDATE stock SET quantity=? WHERE id=?',(q,i)); c.execute('INSERT INTO stock_ledger(stock_id,at,actor,event,before_qty,after_qty,note) VALUES(?,?,?,?,?,?,?)',(i,a.now(),actor,'Physical count',expected,q,note)); msg='Physical count recorded'
 elif path=='/document':
  allowed('admin','doctor'); i=rid(c,b); filename=a.field(b,'filename',150); a.require(bool(re.fullmatch(r'[\w .()-]+\.(pdf|png|jpe?g)',filename,re.I)),'Use PDF, PNG or JPEG with a simple filename'); raw=base64.b64decode(a.field(b,'data',2_800_000),validate=True); a.require(0<len(raw)<=2_000_000,'Maximum document size is 2 MB'); a.require(raw.startswith((b'%PDF-',b'\x89PNG\r\n\x1a\n',b'\xff\xd8\xff')),'Unsupported document signature'); c.execute('INSERT INTO documents(resident_id,title,kind,filename,payload,sha256,actor,created) VALUES(?,?,?,?,?,?,?,?)',(i,a.field(b,'title',150),pick(b,'kind',('Prescription','Discharge summary','Other clinical document')),filename,doc_cipher().encrypt(raw),hashlib.sha256(raw).hexdigest(),actor,a.now())); msg='Encrypted document saved'
 elif path=='/document_delete':
  allowed('admin','doctor'); a.require(not a.ops.pilot(c),'Document deletion is only available in fictional demo workspaces')
  i=a.integer(b,'id',1,10**9); a.require(b.get('confirmed') is True,'Confirm document deletion')
  r=a.one(c,"SELECT id,resident_id FROM documents WHERE id=? AND deleted_at=''",(i,)); a.require(r,'Document already deleted or not found')
  reason=a.field(b,'reason',500); a.require(isinstance(b.get('reason'),str),'Enter a reason')
  # Retain an inert tombstone to avoid reusing document IDs; clear the active payload.
  c.execute("UPDATE documents SET payload=?,deleted_at=? WHERE id=?",(b'',a.now(),i))
  a.audit(c,actor,'Document deleted',f"Document #{i}; resident #{r['resident_id']}; reason: {reason}"); return {'message':'Document deleted'}
 elif path=='/appointment':
  i=rid(c,b); scheduled=stamp(b,'scheduled',True); c.execute('INSERT INTO appointments(resident_id,scheduled,provider,purpose,actor,created) VALUES(?,?,?,?,?,?)',(i,scheduled,a.field(b,'provider',150),a.field(b,'purpose',500),actor,a.now())); msg='Appointment recorded'
 elif path=='/appointment_close':
  i=a.integer(b,'id',1,10**9); r=a.one(c,'SELECT * FROM appointments WHERE id=?',(i,)); a.require(r and r['status']=='Scheduled','Appointment already closed or not found'); c.execute('UPDATE appointments SET status=?,outcome=?,resolved_by=?,resolved_at=? WHERE id=?',(pick(b,'status',('Completed','Cancelled')),a.field(b,'outcome',1000),actor,a.now(),i)); msg='Appointment updated'
 else: return None
 a.audit(c,actor,msg,'Record '+str(i) if path!='/handover' else 'Shift '+shift); return {'message':msg}
def download(c,user,id):
 a.require(user['role'] in ('admin','doctor','caregiver'),'Document download not allowed'); r=a.one(c,"SELECT * FROM documents WHERE id=? AND deleted_at=''",(id,)); a.require(r,'Document not found'); raw=doc_cipher().decrypt(r['payload']); a.require(hmac.compare_digest(hashlib.sha256(raw).hexdigest(),r['sha256']),'Document integrity check failed'); a.audit(c,user['username'],'Document downloaded',str(id)); return raw,r['filename']
def qr(c,id):
 a.require(a.one(c,'SELECT id FROM residents WHERE id=?',(id,)),'Resident not found')
 try: import qrcode
 except ImportError: raise ValueError('Install qrcode[pil] using the optional requirements')
 out=io.BytesIO(); qrcode.make('CB-'+str(id)).save(out,format='PNG'); return out.getvalue()

def seed_demo(c):
 """Fictional demonstration-only care records; never called in pilot or existing workspaces."""
 for delta,value in [(3,'72'),(2,'74'),(1,'73')]:
  observed=(ind.local_now()-timedelta(days=delta)).replace(hour=9,minute=0).isoformat(timespec='minutes'); c.execute('INSERT INTO observations(resident_id,kind,value,unit,observed,note,actor,created) VALUES(?,?,?,?,?,?,?,?)',(1,'Pulse',value,'bpm',observed,'Fictional training observation','Demo caregiver',observed))
 yesterday=(ind.local_now()-timedelta(days=1)).isoformat(timespec='minutes'); tomorrow=(ind.local_now()+timedelta(days=1)).replace(hour=10,minute=0).isoformat(timespec='minutes'); c.execute('INSERT INTO care_notes(resident_id,kind,detail,observed,actor,created) VALUES(?,?,?,?,?,?)',(1,'Daily care','Fictional record: resident requested a reminder before morning rounds.',yesterday,'Demo caregiver',yesterday)); c.execute('INSERT INTO appointments(resident_id,scheduled,provider,purpose,actor,created) VALUES(?,?,?,?,?,?)',(2,tomorrow,'Demo clinic','Fictional scheduled follow-up','Demo caregiver',yesterday)); c.execute("UPDATE residents SET emergency_name='Demo emergency contact',emergency_notes='Fictional contact; no real telephone number' WHERE id=1")
