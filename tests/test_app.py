import os, sys, tempfile, unittest, base64, threading, json, urllib.request, urllib.error, http.cookiejar
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
class CareBridgeTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory(); app.DB=Path(cls.tmp.name)/'test.db'; app.init(); cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler); threading.Thread(target=cls.server.serve_forever,daemon=True).start(); cls.url='http://127.0.0.1:'+str(cls.server.server_port)
 @classmethod
 def tearDownClass(cls): cls.server.shutdown(); cls.server.server_close(); cls.tmp.cleanup()
 def client(self,role):
  op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); csrf=''
  def req(path,b=None,expected=200):
   try:
    r=op.open(urllib.request.Request(self.url+'/api/'+path,data=json.dumps(b).encode() if b is not None else None,headers={'Content-Type':'application/json','X-CSRF-Token':csrf})); code=r.status
   except urllib.error.HTTPError as e: r=e; code=e.code
   self.assertEqual(code,expected); return json.load(r)
  csrf=req('login',{'username':role,'password':'Demo@123'})['csrf']; return req
 def test_01_seed_and_forecast(self):
  s=self.client('admin')('state'); self.assertEqual(len(s['residents']),6); self.assertEqual(len(s['doses']),135); self.assertEqual(next(x['days'] for x in s['forecasts'] if x['medicine']=='Metformin'),4); self.assertEqual(next(x['usable'] for x in s['forecasts'] if x['medicine']=='Paracetamol'),0); self.assertTrue(any(x['score']>0 for x in s['summaries']))
 def test_02_safety_and_permissions(self):
  d=self.client('doctor'); n=self.client('caregiver'); self.assertEqual(d('check',{'resident_id':5,'medicine':'Aspirin'})['alerts'][0]['type'],'Interaction'); self.assertEqual(d('check',{'resident_id':2,'medicine':'Aspirin'})['alerts'][0]['type'],'Allergy'); self.assertEqual(d('check',{'resident_id':1,'medicine':'Amlodipine'})['alerts'][0]['type'],'Duplicate'); n('prescription',{'resident_id':5,'medicine':'Aspirin'},400); d('stock',{'medicine':'Aspirin'},400)
 def test_03_scan_and_stock(self):
  n=self.client('caregiver'); text='METFORMIN 500 mg\nBATCH: TEST550\nEXPIRY: 12/2030'; r=n('scan',{'text':text}); self.assertEqual((r['medicine'],r['batch'],r['expiry']),('Metformin','TEST550','2030-12-31')); n('stock',{**r,'quantity':25}); self.assertEqual(next(x['quantity'] for x in n('state')['stock'] if x['batch']=='TEST550'),25)
 def test_04_ocr_image(self):
  if not app.ocr_path(): self.skipTest('Tesseract not installed')
  n=self.client('caregiver'); raw=(app.ROOT/'static'/'sample-label.png').read_bytes(); r=n('scan',{'image':base64.b64encode(raw).decode()}); self.assertEqual((r['medicine'],r['batch'],r['expiry']),('Metformin','DEMO550','2030-12-31'))
 def test_05_dose_and_duplicate(self):
  n=self.client('caregiver'); s=n('state'); d=next(x for x in s['doses'] if x['day']==s['today'] and x['medicine']=='Amlodipine'); q=next(x['quantity'] for x in s['stock'] if x['medicine']=='Amlodipine'); n('dose',{'id':d['id'],'status':'Given','note':'Synthetic test','confirmed':'on'}); n('dose',{'id':d['id'],'status':'Given','note':'Duplicate','confirmed':'on'},400); s=n('state'); self.assertEqual(next(x['quantity'] for x in s['stock'] if x['medicine']=='Amlodipine'),q-1); self.assertEqual(next(x['status'] for x in s['doses'] if x['id']==d['id']),'Given')
 def test_06_resident_prescription_and_stop(self):
  a=self.client('admin'); d=self.client('doctor'); a('resident',{'name':'Fictional Test','age':70,'room':'T-1','conditions':'','allergies':'','notes':''}); rid=next(x['id'] for x in a('state')['residents'] if x['name']=='Fictional Test'); b={'resident_id':rid,'medicine':'Paracetamol','strength':'500 mg','units':1,'times':'23:59','start':app.today(),'instructions':'Synthetic test','ack':False}; d('prescription',b); s=d('state'); p=next(x for x in s['prescriptions'] if x['resident_id']==rid); self.assertTrue(any(x['rx_id']==p['id'] and x['day']==s['today'] for x in s['doses'])); d('stop',{'id':p['id']}); self.assertFalse(next(x['active'] for x in d('state')['prescriptions'] if x['id']==p['id']))
 def test_07_chat(self):
  n=self.client('caregiver'); self.assertIn('Lakshmi Rao',n('chat',{'question':'What is Lakshmi’s schedule today?'})['answer']); self.assertIn('cannot provide clinical advice',n('chat',{'question':'Should I give aspirin?'})['answer'])
 def test_08_csrf_and_persistence(self):
  with app.conn() as c: self.assertTrue(app.one(c,"SELECT * FROM residents WHERE name='Fictional Test'")); self.assertTrue(app.rows(c,'SELECT * FROM movements'))
  with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(self.url+'/api/state')
  self.assertEqual(e.exception.code,401)
 def test_09_camera_permissions(self):
  doctor=self.client('doctor');doctor('ocr-languages',expected=403);doctor('scan',{'images':['x']},400)
  staff=self.client('caregiver');self.assertIn('hin',staff('ocr-languages')['languages']);staff('scan',{'images':[]},400)
if __name__=='__main__': unittest.main(verbosity=2)
