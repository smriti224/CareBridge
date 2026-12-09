import india as ind
"""Operational safeguards. Pilot mode is for supervised evaluation, not clinical clearance."""
import os, re, secrets, sqlite3, ssl, smtplib, time, tempfile
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlparse
import app as a

def migrate(c):
 c.executescript('''CREATE TABLE IF NOT EXISTS workspace(mode TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS alerts_work(id INTEGER PRIMARY KEY, key TEXT UNIQUE, kind TEXT, title TEXT, detail TEXT, opened TEXT, acknowledged TEXT DEFAULT '', ack_by TEXT DEFAULT '', ack_note TEXT DEFAULT '', closed TEXT DEFAULT '', sent INTEGER DEFAULT 0, retry_at REAL DEFAULT 0, delivery TEXT DEFAULT 'Not sent');
 CREATE TABLE IF NOT EXISTS incidents(id INTEGER PRIMARY KEY, resident_id INTEGER REFERENCES residents(id), created TEXT, actor TEXT, description TEXT, status TEXT DEFAULT 'Open', resolution TEXT DEFAULT '', resolved_by TEXT DEFAULT '', resolved_at TEXT DEFAULT '');
 CREATE TABLE IF NOT EXISTS extra_rules(id INTEGER PRIMARY KEY, kind TEXT, first TEXT, second TEXT, message TEXT, source TEXT, author TEXT, created TEXT, UNIQUE(kind,first,second));''')
 for table,col,decl in [('users','enabled','INTEGER NOT NULL DEFAULT 1'),('users','must_change','INTEGER NOT NULL DEFAULT 0'),('residents','allergy_status',"TEXT NOT NULL DEFAULT 'Unknown'"),('prescriptions','review_state',"TEXT NOT NULL DEFAULT 'Legacy'"),('prescriptions','review_by',"TEXT NOT NULL DEFAULT ''"),('prescriptions','review_note',"TEXT NOT NULL DEFAULT ''"),('prescriptions','route',"TEXT NOT NULL DEFAULT ''"),('prescriptions','form',"TEXT NOT NULL DEFAULT ''"),('stock','barcode',"TEXT NOT NULL DEFAULT ''"),('stock','quarantined','INTEGER NOT NULL DEFAULT 0'),('stock','form',"TEXT NOT NULL DEFAULT ''")]:
  if col not in {r[1] for r in c.execute('PRAGMA table_info('+table+')')}: c.execute(f'ALTER TABLE {table} ADD COLUMN {col} {decl}')
 requested=os.getenv('CAREBRIDGE_MODE','demo').lower(); a.require(requested in ('demo','pilot'),'Invalid workspace mode')
 mode=c.execute('SELECT mode FROM workspace').fetchone()
 if mode: a.require(mode[0]==requested,'Database mode mismatch: use a separate database for pilot mode.'); return
 if requested=='pilot':
  a.require(not c.execute('SELECT count(*) FROM users').fetchone()[0],'Use a new empty database for pilot mode; demo data cannot be converted.')
 c.execute('INSERT INTO workspace VALUES(?)',(requested,))

def pilot(c): return c.execute('SELECT mode FROM workspace').fetchone()[0]=='pilot'
def bootstrap(c):
 if not pilot(c): return False
 password=os.getenv('CAREBRIDGE_ADMIN_PASSWORD',''); a.require(len(password)>=14 and password not in ('Demo@123','REPLACE_WITH_UNIQUE_RANDOM_PASSWORD'),'Set CAREBRIDGE_ADMIN_PASSWORD to a unique password of at least 14 characters before first pilot launch.')
 salt=secrets.token_hex(16); c.execute('INSERT INTO users(username,name,role,salt,password,must_change) VALUES(?,?,?,?,?,1)',('admin','Workspace administrator','admin',salt,a.pw_hash(password,salt))); a.audit(c,'System','Pilot initialized','Empty evaluation workspace'); return True

def sync_alerts(c):
 active={}
 for d in a.rows(c,"SELECT d.*,p.medicine,r.name FROM doses d JOIN prescriptions p ON p.id=d.rx_id JOIN residents r ON r.id=p.resident_id WHERE d.status IN ('Pending','Missed','Refused')"):
  if d['status']=='Pending' and (d['day']+'T'+d['at'])>ind.local_now().strftime('%Y-%m-%dT%H:%M'): continue
  active['dose:'+str(d['id'])]=('Dose',d['name']+' · '+d['medicine'],('Overdue' if a.overdue(d) else 'Due now')+' · '+d['day']+' '+d['at'] if d['status']=='Pending' else d['status']+' · '+d['day']+' '+d['at'])
 for f in a.forecasts(c):
  if f['days'] is not None and f['days']<=7: active['stock:'+f['medicine']+':'+f['strength']+':'+f['form']]=('Stock',f['medicine']+' '+f['strength']+' '+f['form'],str(f['days'])+' full days projected')
 for b in a.rows(c,'SELECT * FROM stock WHERE quantity>0 AND quarantined=0 AND expiry<=?',((ind.local_now().date()+timedelta(days=30)).isoformat(),)):
  active['expiry:'+str(b['id'])]=('Expiry',b['medicine']+' · '+b['batch'],'Expiry '+b['expiry'])
 for k,(kind,title,detail) in active.items():
  c.execute('''INSERT INTO alerts_work(key,kind,title,detail,opened) VALUES(?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET title=excluded.title,detail=excluded.detail,opened=CASE WHEN closed!='' THEN excluded.opened ELSE opened END,acknowledged=CASE WHEN closed!='' THEN '' ELSE acknowledged END,ack_by=CASE WHEN closed!='' THEN '' ELSE ack_by END,ack_note=CASE WHEN closed!='' THEN '' ELSE ack_note END,sent=CASE WHEN closed!='' THEN 0 ELSE sent END,retry_at=CASE WHEN closed!='' THEN 0 ELSE retry_at END,delivery=CASE WHEN closed!='' THEN 'Not sent' ELSE delivery END,closed='' ''',(k,kind,title,detail,a.now()))
 for r in a.rows(c,"SELECT id,key FROM alerts_work WHERE closed=''"):
  if r['key'] not in active: c.execute('UPDATE alerts_work SET closed=? WHERE id=?',(a.now(),r['id']))

def extras(c,user):
 sync_alerts(c); mode=pilot(c); alerts=a.rows(c,"SELECT * FROM alerts_work WHERE closed='' ORDER BY acknowledged!='',opened")
 for r in alerts: r['escalated']=not r['acknowledged'] and datetime.fromisoformat(r['opened'])<=ind.local_now()-timedelta(minutes=30)
 return {'mode':'pilot' if mode else 'demo','work_alerts':alerts,'incidents':a.rows(c,'SELECT i.*,r.name resident FROM incidents i JOIN residents r ON r.id=i.resident_id ORDER BY i.id DESC LIMIT 200'),'rules':a.rows(c,'SELECT * FROM extra_rules ORDER BY id DESC'),'accounts':a.rows(c,'SELECT username,name,role,enabled,must_change FROM users ORDER BY username') if user['role']=='admin' else [],'email_configured':bool(os.getenv('CAREBRIDGE_SMTP_HOST') and os.getenv('CAREBRIDGE_ALERT_TO')),'backup_configured':bool(os.getenv('CAREBRIDGE_BACKUP_KEY')),'must_change':bool(a.one(c,'SELECT must_change FROM users WHERE username=?',(user['username'],))['must_change'])}

def extra_check(c,rid,m,active,allergies):
 out=[]
 for r in a.rows(c,'SELECT * FROM extra_rules'):
  x,y=r['first'],r['second']; hit=(m==x and y in active) or (m==y and x in active) if r['kind']=='Interaction' else (m==x and y in allergies)
  if hit: out.append({'type':r['kind'],'message':r['message'],'source':r['source']})
 return out

def invalidate(username):
 for token,s in list(a.SESSIONS.items()):
  if s['user']['username']==username: a.SESSIONS.pop(token,None)

def action(c,u,path,b):
 role=u['role']; actor=u['username']; f=a.field; req=a.require; isadmin=lambda:req(role=='admin','Administrator required'); isdoc=lambda:req(role=='doctor','Doctor required')
 if path=='/account':
  isadmin(); username=f(b,'username',40).lower(); req(re.fullmatch('[a-z0-9_.-]{3,40}',username),'Use 3–40 letters, numbers, dots or hyphens'); name=f(b,'name'); r=f(b,'role'); req(r in a.ROLES,'Invalid role'); password=f(b,'password',128); req(len(password)>=14,'Use at least 14 characters'); salt=secrets.token_hex(16); c.execute('INSERT INTO users(username,name,role,salt,password,must_change) VALUES(?,?,?,?,?,1)',(username,name,r,salt,a.pw_hash(password,salt))); a.audit(c,actor,'Account created',username+' · '+r); return {'message':'Account created; password change required at first login'}
 if path=='/account_status':
  isadmin(); username=f(b,'username'); req(username!=actor,'Cannot disable your own account'); target=a.one(c,'SELECT * FROM users WHERE username=?',(username,)); req(target,'Account not found'); enabled=b.get('enabled') is True; c.execute('UPDATE users SET enabled=? WHERE username=?',(enabled,username)); invalidate(username); a.audit(c,actor,'Account status changed',username+' · '+str(enabled)); return {'message':'Account updated'}
 if path=='/account_reset':
  isadmin(); username=f(b,'username'); req(username!=actor,'Use change password for your own account'); password=f(b,'password',128); req(len(password)>=14,'Use at least 14 characters'); req(a.one(c,'SELECT id FROM users WHERE username=?',(username,)),'Account not found'); salt=secrets.token_hex(16); c.execute('UPDATE users SET salt=?,password=?,must_change=1 WHERE username=?',(salt,a.pw_hash(password,salt),username)); invalidate(username); a.audit(c,actor,'Password reset',username); return {'message':'Temporary password set'}
 if path=='/ack_alert':
  sync_alerts(c); r=a.one(c,"SELECT * FROM alerts_work WHERE id=? AND closed=''",(a.integer(b,'id',1,10**9),)); req(r and not r['acknowledged'],'Alert already acknowledged or closed'); note=f(b,'note',500); c.execute('UPDATE alerts_work SET acknowledged=?,ack_by=?,ack_note=? WHERE id=?',(a.now(),actor,note,r['id'])); a.audit(c,actor,'Alert acknowledged',r['key']+' · '+note); return {'message':'Acknowledged; underlying issue remains open'}
 if path=='/incident':
  rid=a.integer(b,'resident_id',1,10**9); req(a.one(c,'SELECT id FROM residents WHERE id=?',(rid,)),'Resident not found'); desc=f(b,'description',2000); c.execute('INSERT INTO incidents(resident_id,created,actor,description) VALUES(?,?,?,?)',(rid,a.now(),actor,desc)); a.audit(c,actor,'Incident reported',str(rid)); return {'message':'Incident recorded; contact the responsible care professional directly'}
 if path=='/resolve_incident':
  req(role in ('admin','doctor'),'Doctor or admin required'); i=a.integer(b,'id',1,10**9); note=f(b,'resolution',2000); req(c.execute("UPDATE incidents SET status='Resolved',resolution=?,resolved_by=?,resolved_at=? WHERE id=? AND status='Open'",(note,actor,a.now(),i)).rowcount==1,'Open incident not found'); a.audit(c,actor,'Incident resolved',str(i)); return {'message':'Incident resolved'}
 if path=='/rule':
  isdoc(); kind=f(b,'kind'); req(kind in ('Allergy','Interaction'),'Invalid rule type'); x,y=a.norm(f(b,'first')),a.norm(f(b,'second')); req(x!=y,'Use distinct ingredients or allergy terms'); src=f(b,'source',1000); url=urlparse(src); req(url.scheme=='https' and url.hostname and not url.username,'Use a valid HTTPS reference'); req(b.get('verified') in (True,'on'),'Confirm professional verification'); c.execute('INSERT INTO extra_rules(kind,first,second,message,source,author,created) VALUES(?,?,?,?,?,?,?)',(kind,x,y,f(b,'message',500),src,actor,a.now())); a.audit(c,actor,'Local screening rule added',kind+' '+x+' / '+y); return {'message':'Local rule saved; not comprehensive clinical coverage'}
 if path=='/review_rx':
  isdoc(); i=a.integer(b,'id',1,10**9); p=a.one(c,"SELECT * FROM prescriptions WHERE id=? AND review_state='Pending'",(i,)); req(p,'Pending prescription not found'); req(p['approved_by']!=actor,'Independent second doctor required'); note=f(b,'note',1000); approve=b.get('approve') is True
  if approve:
   r=a.one(c,'SELECT * FROM residents WHERE id=?',(p['resident_id'],)); req(r['allergy_status']!='Unknown','Allergy status is unknown'); warnings=a.check(c,p['resident_id'],p['medicine']); req(not any(x['type'] in ('Allergy','Duplicate') for x in warnings),'Allergy or duplicate match blocks approval'); req(b.get('verified') in (True,'on'),'Confirm independent prescription and clinical reference review'); start=max(p['start'],a.today()); c.execute("UPDATE prescriptions SET active=1,review_state='Approved',review_by=?,review_note=?,start=? WHERE id=?",(actor,note,start,i)); a.generate(c,a.today()); c.execute("UPDATE doses SET status='Cancelled',note='Scheduled before independent approval',recorded=?,staff=? WHERE rx_id=? AND status='Pending' AND day=? AND at<?",(a.now(),actor,i,a.today(),ind.local_now().strftime('%H:%M')))
  else: c.execute("UPDATE prescriptions SET review_state='Rejected',review_by=?,review_note=? WHERE id=?",(actor,note,i))
  a.audit(c,actor,'Prescription '+('approved' if approve else 'rejected'),str(i)+' · '+note); return {'message':'Review recorded'}
 if path=='/quarantine':
  req(role in ('admin','caregiver'),'Stock role required'); i=a.integer(b,'id',1,10**9); note=f(b,'note',500); req(c.execute('UPDATE stock SET quarantined=1 WHERE id=? AND quarantined=0',(i,)).rowcount==1,'Available batch not found'); a.audit(c,actor,'Batch quarantined',str(i)+' · '+note); return {'message':'Batch quarantined; excluded from available stock'}
 if path=='/backup':
  isadmin(); p=backup(); a.audit(c,actor,'Encrypted backup created',p.name); return {'message':'Encrypted backup created: '+p.name}
 return None

def backup():
 from cryptography.fernet import Fernet
 key=os.getenv('CAREBRIDGE_BACKUP_KEY'); a.require(key,'Configure CAREBRIDGE_BACKUP_KEY first (see README)'); cipher=Fernet(key.encode()); folder=Path(os.getenv('CAREBRIDGE_BACKUP_DIR',str(a.DB.parent/'backups'))); folder.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory() as tmp:
  db=Path(tmp)/'snapshot.db'
  from contextlib import closing
  with closing(sqlite3.connect(a.DB)) as source, closing(sqlite3.connect(db)) as dest: source.backup(dest); a.require(dest.execute('PRAGMA integrity_check').fetchone()[0]=='ok','Backup integrity check failed')
  data=cipher.encrypt(db.read_bytes())
 p=folder/('carebridge-'+ind.local_now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)+'.db.enc'); p.write_bytes(data); return p

def send_mail(escalated):
 host=os.getenv('CAREBRIDGE_SMTP_HOST'); to=os.getenv('CAREBRIDGE_ESCALATE_TO' if escalated else 'CAREBRIDGE_ALERT_TO'); a.require(host and to,'SMTP recipient not configured'); msg=EmailMessage(); msg['From']=os.environ['CAREBRIDGE_SMTP_FROM']; msg['To']=to; msg['Subject']='CareBridge: '+('unacknowledged alert escalation' if escalated else 'new operational alert'); msg.set_content('An operational alert requires attention. Sign in to your CareBridge workspace. No resident information is included.');
 with smtplib.SMTP(host,int(os.getenv('CAREBRIDGE_SMTP_PORT','587')),timeout=15) as s:
  s.starttls(context=ssl.create_default_context()); username=os.getenv('CAREBRIDGE_SMTP_USER');
  if username: s.login(username,os.environ['CAREBRIDGE_SMTP_PASSWORD'])
  s.send_message(msg)

def worker():
 last_backup=''
 while True:
  try:
   with a.LOCK,a.conn() as c:
    a.catchup(c); sync_alerts(c); jobs=a.rows(c,"SELECT * FROM alerts_work WHERE closed='' AND acknowledged='' AND retry_at<=?",(time.time(),))
   if os.getenv('CAREBRIDGE_SMTP_HOST') and os.getenv('CAREBRIDGE_MODE')=='pilot':
    for j in jobs:
     stage=2 if j['sent']==1 and datetime.fromisoformat(j['opened'])<=ind.local_now()-timedelta(minutes=30) and os.getenv('CAREBRIDGE_ESCALATE_TO') else 1 if j['sent']==0 else 0
     if not stage: continue
     try: send_mail(stage==2); msg='SMTP accepted '+('escalation' if stage==2 else 'notification'); sent=stage; retry=0
     except Exception: msg='Delivery failed; retry scheduled'; sent=j['sent']; retry=time.time()+300
     with a.LOCK,a.conn() as c: c.execute('UPDATE alerts_work SET sent=?,delivery=?,retry_at=? WHERE id=? AND opened=?',(sent,msg,retry,j['id'],j['opened']))
   if os.getenv('CAREBRIDGE_BACKUP_KEY') and last_backup!=a.today():
    backup(); last_backup=a.today()
  except Exception as e: print('Operations worker error:',type(e).__name__,flush=True)
  time.sleep(60)
