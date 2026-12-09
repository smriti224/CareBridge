"""Persistent, single-server reference catalogue maintenance; no clinical data leaves the server."""
import io, os, time, csv, sqlite3, logging
from datetime import datetime, timezone
import drug_catalog as dc
import app as a

MAX_UPLOAD=6_000_000
REFRESH=7*86400
RETRY=86400

def migrate(c):
 c.executescript('''CREATE TABLE IF NOT EXISTS drug_jobs(id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, actor TEXT NOT NULL, state TEXT NOT NULL, stage TEXT NOT NULL, created REAL NOT NULL, finished REAL, count INTEGER NOT NULL DEFAULT 0, detail TEXT NOT NULL DEFAULT '', release TEXT NOT NULL DEFAULT '', payload TEXT NOT NULL DEFAULT '', delimiter TEXT NOT NULL DEFAULT ',');
 CREATE TABLE IF NOT EXISTS drug_job_settings(id INTEGER PRIMARY KEY CHECK(id=1), auto INTEGER NOT NULL CHECK(auto IN(0,1)));
 CREATE UNIQUE INDEX IF NOT EXISTS one_drug_job ON drug_jobs((1)) WHERE state IN ('queued','running');''')
 c.execute('INSERT OR IGNORE INTO drug_job_settings VALUES(1,?)',(int(os.getenv('CAREBRIDGE_DRUG_AUTO','1')!='0'),))

def status(c):
 jobs=a.rows(c,'SELECT id,source,actor,state,stage,created,finished,count,detail,release FROM drug_jobs ORDER BY id DESC LIMIT 10')
 return {**dc.stats(c),'auto':bool(c.execute('SELECT auto FROM drug_job_settings WHERE id=1').fetchone()[0]),'jobs':jobs,'refresh_days':7,'retry_hours':24,'max_upload':MAX_UPLOAD}

def enqueue(c,source,actor,release='',payload='',delimiter=','):
 if c.execute("SELECT 1 FROM drug_jobs WHERE state IN ('queued','running')").fetchone(): raise ValueError('A catalogue job is already in progress; wait for it to finish.')
 cur=c.execute("INSERT INTO drug_jobs(source,actor,state,stage,created,release,payload,delimiter) VALUES(?,?,'queued','Queued',?,?,?,?)",(source,actor,time.time(),release,payload,delimiter))
 a.audit(c,actor,'Drug catalogue job queued',source)
 return {'message':'Catalogue job queued','id':cur.lastrowid}

def action(c,user,path,b):
 if user['role']!='admin': raise PermissionError('Administrator access required')
 actor=user['username']
 if path=='/api/drug-sync': return enqueue(c,'RxNorm',actor,'Public RxNorm API retrieval')
 if path=='/api/drug-auto':
  if type(b.get('enabled')) is not bool: raise ValueError('Invalid automatic update setting')
  c.execute('UPDATE drug_job_settings SET auto=? WHERE id=1',(int(b['enabled']),)); a.audit(c,actor,'Automatic drug updates changed',str(b['enabled'])); return {'message':'Update preference saved'}
 if path=='/api/drug-import':
  if b.get('accept_license') is not True: raise ValueError('Confirm you have reviewed and accepted the applicable licence')
  if b.get('replace') is not True: raise ValueError('Confirm replacement of the existing Indian catalogue')
  release=dc.clean(b.get('release')); payload=b.get('text'); fmt=b.get('format')
  if not release or len(release)>120: raise ValueError('Enter a source release identifier (maximum 120 characters)')
  if not isinstance(payload,str) or not payload.strip() or len(payload.encode('utf-8'))>MAX_UPLOAD or fmt not in ('csv','tsv'): raise ValueError('Upload a normalized UTF-8 CSV or TSV of at most 6 MB')
  return enqueue(c,'CDCI local import',actor,release,payload,'\t' if fmt=='tsv' else ',')
 raise ValueError('Unknown catalogue operation')

def schedule(c,now=None):
 now=time.time() if now is None else now
 if not c.execute('SELECT auto FROM drug_job_settings WHERE id=1').fetchone()[0] or c.execute("SELECT 1 FROM drug_jobs WHERE state IN ('queued','running')").fetchone(): return False
 last=c.execute("SELECT finished,state FROM drug_jobs WHERE source='RxNorm' ORDER BY id DESC LIMIT 1").fetchone()
 if last and last['finished'] is not None and now-last['finished']< (REFRESH if last['state']=='complete' else RETRY): return False
 sync=c.execute("SELECT updated FROM drug_sync WHERE source='RxNorm'").fetchone()
 if sync:
  try:
   if now-datetime.fromisoformat(sync['updated']).timestamp()<REFRESH: return False
  except (ValueError,TypeError): pass
 enqueue(c,'RxNorm','System','Public RxNorm API retrieval'); return True

def recover(c):
 c.execute("UPDATE drug_jobs SET state='failed',stage='Interrupted',detail='Server stopped during maintenance. Previous committed catalogue retained; retry if needed.',finished=?,payload='' WHERE state='running'",(time.time(),))

def stage(i,label):
 with a.LOCK,a.conn() as c: c.execute("UPDATE drug_jobs SET stage=? WHERE id=? AND state='running'",(label,i))

def run_one():
 with a.LOCK,a.conn() as c:
  job=a.one(c,"SELECT * FROM drug_jobs WHERE state='queued' ORDER BY id LIMIT 1")
  if not job: return False
  i=job['id']; c.execute("UPDATE drug_jobs SET state='running',stage=? WHERE id=?",('Downloading from NLM' if job['source']=='RxNorm' else 'Validating uploaded file',i))
 try:
  # Network and parsing happen outside the clinical write lock.
  if job['source']=='RxNorm':
   records=dc.fetch_rxnorm(); stage(i,'Validating downloaded records')
   # Detect clearly truncated updates before replacing a previously downloaded release.
   with a.LOCK,a.conn() as c: prior=c.execute("SELECT count FROM drug_sync WHERE source='RxNorm'").fetchone()
   if prior and len(records)<prior[0]*0.8: raise ValueError('Downloaded record count unexpectedly decreased; previous catalogue retained')
  else: records=dc.read_india_stream(io.StringIO(job['payload'].lstrip('\ufeff'),newline=''),job['delimiter'])
  stage(i,'Saving catalogue')
  with a.LOCK,a.conn() as c:
   dc.replace_source(c,job['source'],records,job['release']); a.audit(c,job['actor'],'Drug catalogue updated',f"{job['source']}: {len(records)} records; {job['release']}")
   c.execute("UPDATE drug_jobs SET state='complete',stage='Complete',finished=?,count=?,detail='Catalogue available offline',payload='' WHERE id=?",(time.time(),len(records),i))
 except Exception as e:
  # Avoid exposing paths, credentials, raw data or network response contents.
  if job['source']=='RxNorm': detail='Download or validation failed. Check server internet access, DNS, TLS or provider availability; existing catalogue retained.'
  elif isinstance(e,ValueError): detail=str(e)[:240]+'; existing catalogue retained.'
  else: detail='Import failed. Check UTF-8 file format and server storage; existing catalogue retained.'
  logging.warning('Drug job %s failed: %s',i,type(e).__name__)
  with a.LOCK,a.conn() as c:
   c.execute("UPDATE drug_jobs SET state='failed',stage='Failed',finished=?,detail=?,payload='' WHERE id=?",(time.time(),detail,i)); a.audit(c,job['actor'],'Drug catalogue job failed',job['source'])
 return True

def worker():
 with a.LOCK,a.conn() as c: recover(c)
 while True:
  try:
   with a.LOCK,a.conn() as c: schedule(c)
   run_one()
  except Exception: logging.exception('Catalogue worker error')
  time.sleep(3)
