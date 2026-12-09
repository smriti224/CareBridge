import unittest, tempfile, sys, threading, json, urllib.request, urllib.error, http.cookiejar
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app, drug_catalog as dc
class DrugTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory(); cls.old=app.DB; app.DB=Path(cls.tmp.name)/'catalog.db'; app.init(); cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler); threading.Thread(target=cls.server.serve_forever,daemon=True).start(); cls.url='http://127.0.0.1:'+str(cls.server.server_port)
 @classmethod
 def tearDownClass(cls):
  cls.server.shutdown(); cls.server.server_close(); app.DB=cls.old; cls.tmp.cleanup()
 def client(self,role):
  op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); csrf=''
  def req(path,b=None,expected=200):
   try: r=op.open(urllib.request.Request(self.url+'/api/'+path,data=json.dumps(b).encode() if b is not None else None,headers={'Content-Type':'application/json','X-CSRF-Token':csrf}))
   except urllib.error.HTTPError as e: r=e
   self.assertEqual(r.status,expected); return json.load(r)
  csrf=req('login',{'username':role,'password':'Demo@123'})['csrf']; return req
 def test_01_search_and_auth(self):
  a=self.client('admin'); self.assertEqual(a('drugs?q=Dolo')['items'][0]['ingredient'],'Paracetamol'); self.assertEqual(a('drugs?q=Metformin+500')['items'][0]['brand'],'Glycomet 500'); self.assertTrue(a('drugs')['more']); self.assertEqual(a('drugs?q=%25')['items'],[])
  with self.assertRaises(urllib.error.HTTPError) as ctx: urllib.request.urlopen(self.url+'/api/drugs')
  self.assertEqual(ctx.exception.code,401)
 def test_02_ocr_and_reference_validation(self):
  n=self.client('caregiver'); scan=n('scan',{'text':'GLYCOMET 500\nMetformin 500 mg\nBatch: ZX901\nEXP 12/2030'}); item=next(x for x in scan['candidates'] if x['brand']=='Glycomet 500'); b={'medicine':'Metformin','strength':'500 mg','batch':'ZX901','expiry':'2030-12-31','quantity':10,'catalog_id':item['id']}; n('stock',b,400); n('stock',{**b,'catalog_confirm':True,'strength':'1000 mg'},400); n('stock',{**b,'catalog_confirm':True}); self.assertEqual(n('state')['drug_references'][0]['reference']['code'],item['code'])
 def test_03_brand_screening(self):
  d=self.client('doctor'); self.assertTrue(any(x['type']=='Duplicate' for x in d('check',{'resident_id':1,'medicine':'Glycomet 500'})['alerts'])); self.assertTrue(any(x['type']=='Duplicate' for x in d('check',{'resident_id':1,'medicine':'Amlong 5'})['alerts']))
 def test_04_import_and_sync_snapshot(self):
  f=Path(self.tmp.name)/'test.csv'; f.write_text('code,name,ingredient,strength,form,brand\nTEST001,Synthetic entry,Test ingredient,5 mg,tablet,Test brand\n'); records=dc.read_india(f,'Synthetic fixture');
  with app.conn() as c:
   dc.replace_source(c,'CDCI local import',records,'Synthetic fixture'); hit=dc.search(c,'Test brand')['items'][0]; self.assertEqual(hit['code'],'TEST001'); self.assertEqual(dc.search(c,'Test brand','0','Starter')['items'],[]); dc.record_reference(c,'fixture',1,hit,'test'); dc.replace_source(c,'CDCI local import',[('CDCI local import','TEST001','Changed display','Test ingredient','5 mg','tablet','Test brand','Imported',dc.INDIA_SOURCE,dc.stamp())],'v2'); self.assertEqual(dc.by_id(c,hit['id'])['name'],'Changed display'); self.assertEqual(next(x['reference']['name'] for x in dc.references(c) if x['entity']=='fixture'),'Synthetic entry')
  f.write_text('code,name,ingredient,strength,form,brand\n1,one,x,,,\n1,two,y,,,\n'); self.assertRaises(ValueError,dc.read_india,f,'bad')
 def test_05_rxnorm_and_fda_parsers(self):
  payload={'minConceptGroup':{'minConcept':[{'rxcui':str(i),'name':f'Fixture {i}','tty':'IN'} for i in range(100,201)]+[{'rxcui':'300','name':'Fixture tablet','tty':'SCD'}]}}
  with patch.object(dc,'request_json',return_value=payload): records=dc.fetch_rxnorm()
  self.assertEqual(len(records),102); self.assertEqual(records[-1][3],'')
  with app.conn() as c: dc.replace_source(c,'RxNorm',records,'Fixture'); r=dc.search(c,'Fixture 100')['items'][0]
  with patch.object(dc,'request_json',return_value={'results':[{'openfda':{'generic_name':['Fixture 100'],'brand_name':['Fixture product']},'warnings':['Synthetic warning']}]}) as req:
   labels=dc.label_lookup(r)['labels']; self.assertEqual(labels[0]['sections']['warnings'],'Synthetic warning'); self.assertEqual(req.call_args.args[1]['search'],'openfda.generic_name:"Fixture 100"')
  with patch.object(dc,'request_json',side_effect=OSError('offline')): self.assertRaises(ValueError,dc.label_lookup,r)
  with patch.object(dc,'request_json',return_value={'minConceptGroup':{'minConcept':[]}}): self.assertRaises(ValueError,dc.fetch_rxnorm)
  with app.conn() as c: self.assertEqual(next(x['count'] for x in dc.stats(c)['sources'] if x['source']=='RxNorm'),102)
 def test_06_pilot_starter_link_rejected(self):
  with app.conn() as c:
   x=dc.search(c,'Dolo')['items'][0]; self.assertRaises(ValueError,dc.reference,c,{'catalog_id':x['id'],'catalog_confirm':True,'medicine':'Paracetamol','strength':'650 mg'},True)
if __name__=='__main__': unittest.main()
