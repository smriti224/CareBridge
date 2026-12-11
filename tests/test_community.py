import base64, json, os, sys, tempfile, threading, unittest, urllib.request, urllib.error, http.cookiejar
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1])); import app, community as co
class CommunityTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory(); cls.old=app.DB; cls.env=os.environ.copy(); os.environ['CAREBRIDGE_MODE']='demo'; app.DB=Path(cls.tmp.name)/'community.db'; app.init(); cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler); threading.Thread(target=cls.server.serve_forever,daemon=True).start(); cls.url='http://127.0.0.1:'+str(cls.server.server_port)
 @classmethod
 def tearDownClass(cls):
  cls.server.shutdown(); cls.server.server_close(); app.DB=cls.old; os.environ.clear(); os.environ.update(cls.env); cls.tmp.cleanup()
 def client(self,role):
  op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); csrf=''
  def req(path,b=None,expected=200,raw=False):
   try:r=op.open(urllib.request.Request(self.url+'/api/'+path,data=json.dumps(b).encode() if b is not None else None,headers={'Content-Type':'application/json','X-CSRF-Token':csrf})); code=r.status
   except urllib.error.HTTPError as e:r=e; code=e.code
   data=r.read(); self.assertEqual(code,expected,data[:400]); return data if raw else json.loads(data)
  csrf=req('login',{'username':role,'password':'Demo@123'})['csrf'];return req
 def test_01_handover_independent_ack(self):
  a=self.client('admin'); n=self.client('caregiver'); d=self.client('doctor'); n('handover',{'shift':'Night','note':'Fictional handover'}); h=n('state')['handovers'][0]; self.assertIn('overdue_items',json.loads(h['snapshot'])); n('handover_receive',{'id':h['id']},400); d('handover_receive',{'id':h['id']},400); a('handover_receive',{'id':h['id']}); self.assertEqual(a('state')['handovers'][0]['received_by'],'admin'); a('handover_receive',{'id':h['id']},400)
 def test_02_observation_care_appointment(self):
  n=self.client('caregiver'); t=app.ind.local_now().isoformat(timespec='minutes'); b={'resident_id':1,'kind':'Oxygen saturation','value':'101','observed':t}; n('observation',b,400); n('observation',{**b,'value':'97'}); n('observation',{**b,'kind':'Blood pressure','value':'120/80'}); n('observation',{**b,'kind':'Blood pressure','value':'invalid'},400); n('care_note',{'resident_id':1,'kind':'Fall / injury','observed':t,'detail':'Synthetic note'}); n('appointment',{'resident_id':1,'scheduled':t,'provider':'Synthetic clinic','purpose':'Test visit'}); s=n('state'); self.assertEqual(s['observations'][0]['unit'],'mmHg'); self.assertEqual(s['care_notes'][0]['kind'],'Fall / injury'); i=s['appointments'][0]['id']; n('appointment_close',{'id':i,'status':'Completed','outcome':'Synthetic completion'}); self.assertEqual(n('state')['appointments'][0]['status'],'Completed')
 def test_03_reconciliation_no_prescription_changes(self):
  a=self.client('admin'); n=self.client('caregiver'); d=self.client('doctor'); before=a('state')['prescriptions']; n('reconcile',{'resident_id':1,'source':'Synthetic hospital','list_text':'Synthetic discharge list','note':'Verify differences'}); x=d('state')['reconciliations'][0]; self.assertTrue(json.loads(x['snapshot'])); n('reconcile_review',{'id':x['id'],'verified':True,'resolution':'Test'},400); d('reconcile_review',{'id':x['id'],'verified':True,'resolution':'Synthetic review'}); self.assertEqual(a('state')['prescriptions'],before);self.assertEqual(d('state')['reconciliations'][0]['reviewed_by'],'doctor')
 def test_04_stock_ledger_conflict(self):
  a=self.client('admin'); n=self.client('caregiver'); s=a('state'); x=s['stock'][0]; q=x['quantity']; b={'stock_id':x['id'],'expected':q,'count':q+1,'note':'Synthetic physical count','verified':True}; n('stock_count',b,400); a('stock_count',b); a('stock_count',b,400); self.assertEqual(a('state')['stock_ledger'][0]['after_qty'],q+1); n('stock',{'medicine':'Metformin','strength':'500 mg','batch':'LEDGERTEST','expiry':'2030-12-31','quantity':5}); self.assertEqual(a('state')['stock_ledger'][0]['event'],'Stock received'); ds=n('state'); d=next(x for x in ds['doses'] if x['day']==ds['today'] and x['medicine']=='Amlodipine'); n('dose',{'id':d['id'],'status':'Given','confirmed':True,'note':'Synthetic'}); self.assertEqual(a('state')['stock_ledger'][0]['event'],'Dose administration')
 def test_05_emergency_qr(self):
  a=self.client('admin'); n=self.client('caregiver'); b={'resident_id':1,'name':'Fictional Contact','phone':'0000000000','notes':'Test'}; n('emergency',b,400); a('emergency',b); self.assertEqual(next(x for x in n('state')['residents'] if x['id']==1)['emergency_name'],'Fictional Contact');
  try: import qrcode
  except ImportError: self.skipTest('Optional qrcode missing')
  self.assertTrue(n('resident-qr?id=1',raw=True).startswith(b'\x89PNG')); n('resident-qr?id=999999',expected=400)
 def test_06_encrypted_documents(self):
  try:from cryptography.fernet import Fernet
  except ImportError:self.skipTest('Optional cryptography missing')
  os.environ['CAREBRIDGE_DOCUMENT_KEY']=Fernet.generate_key().decode(); a=self.client('admin'); n=self.client('caregiver'); d=self.client('doctor'); raw=b'%PDF-1.4\nSynthetic example'; b={'resident_id':1,'title':'Test file','filename':'test.pdf','kind':'Prescription','data':base64.b64encode(raw).decode()}; n('document',b,400); a('document',{**b,'filename':'test.html'},400); a('document',b); i=a('state')['documents'][0]['id']; self.assertEqual(n('document?id='+str(i),raw=True),raw); self.assertEqual(d('document?id='+str(i),raw=True),raw)
  with app.conn() as c:self.assertNotIn(raw,app.one(c,'SELECT payload FROM documents WHERE id=?',(i,))['payload'])
 def test_07_audit_integrity_and_health(self):
  a=self.client('admin'); n=self.client('caregiver'); self.assertTrue(a('audit-verify')['valid']); n('audit-verify',expected=403); self.assertEqual(json.load(urllib.request.urlopen(self.url+'/health')),{'status':'ok'}); self.assertIn(b'CareBridge',urllib.request.urlopen(self.url+'/manifest.webmanifest').read());
  with app.conn() as c:c.execute("UPDATE audit SET detail='tampered test' WHERE id=1")
  self.assertFalse(a('audit-verify')['valid'])
if __name__=='__main__': unittest.main(verbosity=2)
