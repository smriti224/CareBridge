import unittest, tempfile, threading, os, sys, io, json, http.cookiejar, urllib.request, urllib.error, zipfile
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app, family_reports as fr, drug_catalog as dc, operations as ops
class FamilyReportsTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.old=app.DB;app.DB=Path(self.tmp.name)/'test.db';app.init();self.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);threading.Thread(target=self.server.serve_forever,daemon=True).start();self.url='http://127.0.0.1:'+str(self.server.server_port)
 def tearDown(self):
  self.server.shutdown();self.server.server_close();app.DB=self.old;app.SESSIONS.clear();self.tmp.cleanup()
 def client(self,role,password='Demo@123'):
  op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()));csrf=''
  def request(path,b=None,expected=200,binary=False):
   try:r=op.open(urllib.request.Request(self.url+'/api/'+path,data=json.dumps(b).encode() if b is not None else None,headers={'Content-Type':'application/json','X-CSRF-Token':csrf}))
   except urllib.error.HTTPError as e:r=e
   self.assertEqual(r.status,expected,(path,r.status));return r.read() if binary else json.load(r)
  csrf=request('login',{'username':role,'password':password})['csrf'];return request
 def test_family_data_isolation(self):
  f=self.client('family');s=f('state');self.assertEqual([r['id'] for r in s['residents']],[1]);self.assertTrue(all(x['resident_id']==1 for x in s['doses']));self.assertNotIn('stock',s);self.assertNotIn('staff',s['doses'][0]);self.assertNotIn('allergies',s['doses'][0]);self.assertNotIn('audit',s)
  for path in ('document?id=1','resident-qr?id=1','audit-verify','drugs','drug-label?id=1','dose-history','export','due-alerts','barcode-match?code=1','drug-status','ocr-languages'):f(path,expected=403)
  for path in ('chat','dose','resident','ack_alert','incident','stock','family-access','drug-sync'):f(path,{},403)
  f('scan',{'text':'Metformin'},400)
  f('report?format=xlsx&resident=2',expected=403);f('report?format=pdf&resident=all',expected=403);f('report?format=html&resident=2',expected=403)
 def test_pdf_and_excel_scopes(self):
  from openpyxl import load_workbook
  from pypdf import PdfReader
  f=self.client('family');a=self.client('admin');d=self.client('doctor');n=self.client('caregiver')
  raw=f('report?resident=1&format=xlsx',binary=True);wb=load_workbook(io.BytesIO(raw));data=list(wb['Medication records'].values);self.assertNotIn('Recorded by',data[4]);self.assertTrue(all(x[0]=='Lakshmi Rao' for x in data[5:]));self.assertNotIn('Ramesh Iyer',str(list(wb['Summary'].values)))
  pdf=f('report?resident=1&format=pdf',binary=True);txt=''.join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages);self.assertIn('Lakshmi Rao',txt);self.assertNotIn('Ramesh Iyer',txt);self.assertNotIn('Demo caregiver',txt)
  allraw=a('report?resident=all&format=xlsx',binary=True);allwb=load_workbook(io.BytesIO(allraw));self.assertEqual(len(list(allwb['Summary'].values)[5:]),6);self.assertIn('Recorded by',list(allwb['Medication records'].values)[4]);self.assertTrue(d('report?resident=all&format=pdf',binary=True).startswith(b'%PDF'));n('report?resident=all&format=xlsx',expected=403)
 def test_grant_and_revocation_live(self):
  a=self.client('admin');f=self.client('family');d=self.client('doctor');d('family-access',{},403);a('family-access',{'username':'family','resident_id':2,'reason':'Test','grant':True},400);a('family-access',{'username':'family','resident_id':2,'reason':'Fictional authorized test','grant':True,'consent':True});self.assertEqual({r['id'] for r in f('state')['residents']},{1,2});self.assertTrue(f('report?resident=2&format=pdf',binary=True).startswith(b'%PDF'));a('family-access',{'username':'family','resident_id':1,'reason':'Fictional revocation','grant':False});self.assertEqual([r['id'] for r in f('state')['residents']],[2]);f('report?resident=1&format=pdf',expected=403)
 def test_exact_due_and_recording(self):
  n=self.client('caregiver');fixed=datetime.fromisoformat(app.today()+'T08:00:00+05:30')
  with patch.object(app.ind,'local_now',return_value=fixed):
   data=n('due-alerts');due=next(x for x in data['due'] if x['day']==app.today() and x['at']=='08:00');self.assertFalse(due['overdue']);self.assertTrue(all(x['day']<app.today() or x['at']<='08:00' for x in data['due']));state=n('state');alert=next(x for x in state['work_alerts'] if x['key']=='dose:'+str(due['id']));self.assertIn('Due now',alert['detail']);n('ack_alert',{'id':alert['id'],'note':'Seen'});self.assertIn(due['id'],[x['id'] for x in n('due-alerts')['due']]);n('dose',{'id':due['id'],'status':'Given','confirmed':True,'note':'Synthetic test'});self.assertNotIn(due['id'],[x['id'] for x in n('due-alerts')['due']]);self.assertTrue(n('state')['closed_alerts'])
 def test_scanner_fuzzy_barcode_and_conflicts(self):
  n=self.client('caregiver');r=n('scan',{'text':'METFORMlN 500 mg\nBATCH: TEST123\nEXP: 12/2030'});self.assertTrue(any(x['ingredient'].lower()=='metformin' and 'Similar spelling' in x['match_kind'] for x in r['candidates']));self.assertNotEqual(r['medicine'],'Metformin');n('stock',{'medicine':'Metformin','strength':'500 mg','batch':'BARCODETEST','expiry':'2030-12-31','quantity':2,'barcode':'1234567890123'});self.assertEqual(n('barcode-match?code=1234567890123')['items'][0]['batch'],'BARCODETEST')
 def test_unicode_printable_report(self):
  with app.conn() as c: c.execute("UPDATE residents SET name='ಲಕ್ಷ್ಮಿ <script>' WHERE id=1")
  raw=self.client('family')('report?resident=1&format=html',binary=True).decode();self.assertIn('ಲಕ್ಷ್ಮಿ &lt;script&gt;',raw);self.assertNotIn('Ramesh Iyer',raw);self.assertNotIn('<script>',raw)
 def test_excel_untrusted_text_is_literal(self):
  from openpyxl import load_workbook
  with app.conn() as c:
   c.execute("UPDATE residents SET name='=2+3' WHERE id=1");data=fr.report_data(c,{'username':'family','role':'family'},{'resident':['1']})
  w=load_workbook(io.BytesIO(fr.xlsx(data)));self.assertEqual(w['Summary']['A6'].value,'=2+3');self.assertEqual(w['Summary']['A6'].data_type,'s')
if __name__=='__main__':unittest.main()
