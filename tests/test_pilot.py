import os, sys, unittest, tempfile, subprocess, threading, json, urllib.request, urllib.error, http.cookiejar
from pathlib import Path
from datetime import datetime, timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
class PilotTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory(); cls.old=app.DB; cls.oldenv=os.environ.copy(); os.environ.update(CAREBRIDGE_MODE='pilot',CAREBRIDGE_ADMIN_PASSWORD='Temp-Pilot-Unique-1234'); app.DB=Path(cls.tmp.name)/'pilot.db'; app.init(); cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler); threading.Thread(target=cls.server.serve_forever,daemon=True).start(); cls.url='http://127.0.0.1:'+str(cls.server.server_port); cls.password='Permanent-test-only-1234'
 @classmethod
 def tearDownClass(cls):
  cls.server.shutdown(); cls.server.server_close(); app.DB=cls.old; os.environ.clear(); os.environ.update(cls.oldenv); cls.tmp.cleanup()
 def client(self, username, pw):
  op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); csrf=''
  def req(path,b=None,expected=200):
   try:
    r=op.open(urllib.request.Request(self.url+'/api/'+path,data=json.dumps(b).encode() if b is not None else None,headers={'Content-Type':'application/json','X-CSRF-Token':csrf})); code=r.status
   except urllib.error.HTTPError as e: r=e; code=e.code
   if isinstance(expected,tuple):
    self.assertIn(code,expected); return code,json.load(r)
   self.assertEqual(code,expected,r.read().decode() if code!=expected else ''); return json.load(r)
  csrf=req('login',{'username':username,'password':pw})['csrf']; return req
 def test_01_bootstrap_and_password(self):
  a=self.client('admin','Temp-Pilot-Unique-1234'); self.assertEqual(a('state'),{'must_change':True,'mode':'pilot'}); a('resident',{},403); a('password',{'old':'Temp-Pilot-Unique-1234','new':self.password}); a('state',expected=401); a=self.client('admin',self.password); s=a('state'); self.assertEqual(s['residents'],[]); self.assertEqual(s['stock'],[]); self.assertEqual(len(s['accounts']),1)
  for name,role in [('d1','doctor'),('d2','doctor'),('nurse','caregiver')]:
   name='staff-'+name; a('account',{'username':name,'name':name,'role':role,'password':'Temporary-staff-1234'}); u=self.client(name,'Temporary-staff-1234'); self.assertTrue(u('state')['must_change']); u('password',{'old':'Temporary-staff-1234','new':self.password});
 def test_02_independent_review(self):
  a=self.client('admin',self.password); d1=self.client('staff-d1',self.password); d2=self.client('staff-d2',self.password)
  a('resident',{'name':'Synthetic resident','age':75,'room':'A1','allergy_status':'Unknown'}); rid=a('state')['residents'][0]['id']; self.assertEqual(rid,1)
  b={'resident_id':rid,'medicine':'Metformin','strength':'500 mg','form':'tablet','route':'oral','units':1,'times':app.ind.local_now().strftime('%H:%M'),'start':app.today(),'instructions':'Synthetic evaluation only','reviewed':True}; d1('prescription',b,400)
  a('resident',{'id':rid,'name':'Synthetic resident','age':75,'room':'A1','allergy_status':'None known'}); d1('prescription',b); s=d1('state'); p=s['prescriptions'][0]; self.assertEqual(p['review_state'],'Pending'); self.assertEqual(s['doses'],[]); review={'id':p['id'],'approve':True,'verified':True,'note':'Synthetic clinical reference review'}; d1('review_rx',review,400); d2('review_rx',review); self.assertEqual(d2('state')['prescriptions'][0]['review_state'],'Approved')
 def test_03_physical_verification(self):
  n=self.client('staff-nurse',self.password); a=self.client('admin',self.password); s=n('state'); d=s['doses'][0]; self.assertEqual(d['status'],'Pending'); stock={'medicine':'Metformin','strength':'500 mg','batch':'ABC123','expiry':(app.ind.local_now().date()+timedelta(days=90)).isoformat(),'quantity':10,'form':'tablet','barcode':'123456789'}; n('stock',stock,400); n('stock',{**stock,'verified':True}); batch=n('state')['stock'][0]; b={'id':d['id'],'status':'Given','confirmed':True,'verified_package':True,'resident_code':'CB-1','stock_id':batch['id'],'batch_confirm':'ABC123','barcode':'123456789','note':'Synthetic test'}; n('dose',{**b,'resident_code':'CB-99'},400); n('dose',{**b,'barcode':'BAD'},400); n('dose',{**b,'batch_confirm':'WRONG'},400); from concurrent.futures import ThreadPoolExecutor
  with ThreadPoolExecutor(max_workers=2) as pool:
   fs=[pool.submit(client,'dose',b,(200,400)) for client in (n,a)]; self.assertEqual(sorted(f.result()[0] for f in fs),[200,400])
  n('dose',b,400); self.assertEqual(n('state')['stock'][0]['quantity'],9); a('quarantine',{'id':batch['id'],'note':'Synthetic recall'}); self.assertEqual(n('state')['forecasts'][0]['usable'],0)
 def test_04_incident_alert_rules(self):
  a=self.client('admin',self.password); n=self.client('staff-nurse',self.password); d=self.client('staff-d2',self.password); n('incident',{'resident_id':1,'description':'Synthetic discrepancy'}); i=a('state')['incidents'][0]; n('resolve_incident',{'id':i['id'],'resolution':'Checked'},400); d('resolve_incident',{'id':i['id'],'resolution':'Synthetic review completed'}); self.assertEqual(a('state')['incidents'][0]['status'],'Resolved'); al=next(x for x in a('state')['work_alerts'] if x['kind']=='Stock'); n('ack_alert',{'id':al['id'],'note':'Request assigned'}); self.assertEqual(next(x for x in a('state')['work_alerts'] if x['id']==al['id'])['ack_by'],'staff-nurse'); r={'kind':'Interaction','first':'test ingredient a','second':'test ingredient b','message':'Synthetic test only','source':'https://example.org','verified':True}; n('rule',r,400); d('rule',r); self.assertEqual(len(a('state')['rules']),1)
 def test_05_revocation_and_backup(self):
  a=self.client('admin',self.password); n=self.client('staff-nurse',self.password); a('account_status',{'username':'staff-nurse','enabled':False}); n('state',expected=401)
  try: from cryptography.fernet import Fernet
  except ImportError: self.skipTest('Optional cryptography dependency absent')
  os.environ['CAREBRIDGE_BACKUP_KEY']=Fernet.generate_key().decode(); os.environ['CAREBRIDGE_BACKUP_DIR']=str(Path(self.tmp.name)/'backup'); a('backup',{}); p=next(Path(os.environ['CAREBRIDGE_BACKUP_DIR']).glob('*.enc')); self.assertFalse(p.read_bytes().startswith(b'SQLite')); dest=Path(self.tmp.name)/'restored.db'; subprocess.run([sys.executable,str(app.ROOT/'restore_backup.py'),str(p),str(dest)],check=True,capture_output=True); self.assertTrue(dest.exists()); import sqlite3
  with sqlite3.connect(dest) as c: self.assertEqual(c.execute('SELECT count(*) FROM residents').fetchone()[0],1)
if __name__=='__main__': unittest.main(verbosity=2)
