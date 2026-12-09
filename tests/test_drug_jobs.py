import os,sys,tempfile,unittest,threading,time,json,http.cookiejar,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app,drug_jobs as dj,drug_catalog as dc

def records(n=120): return [('RxNorm',str(i+100),'Synthetic ingredient '+str(i),'Synthetic ingredient '+str(i),'','','','IN',dc.RX_SOURCE,dc.stamp()) for i in range(n)]
CSV='code,name,ingredient,strength,form,brand\nSYN001,Synthetic brand,Synthetic ingredient,5 mg,tablet,Synthetic brand\n'
class DrugJobTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.old=app.DB;self.env=os.environ.copy();os.environ['CAREBRIDGE_MODE']='demo';os.environ.pop('CAREBRIDGE_DRUG_AUTO',None);app.DB=Path(self.tmp.name)/'jobs.db';app.init()
  self.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);threading.Thread(target=self.server.serve_forever,daemon=True).start();self.url='http://127.0.0.1:'+str(self.server.server_port)
 def tearDown(self): self.server.shutdown();self.server.server_close();app.DB=self.old;os.environ.clear();os.environ.update(self.env);self.tmp.cleanup()
 def client(self,role):
  op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); csrf=''
  def req(path,b=None,expected=200):
   try:r=op.open(urllib.request.Request(self.url+'/api/'+path,data=json.dumps(b).encode() if b is not None else None,headers={'Content-Type':'application/json','X-CSRF-Token':csrf}));code=r.status
   except urllib.error.HTTPError as e:r=e;code=e.code
   self.assertEqual(code,expected);return json.load(r)
  csrf=req('login',{'username':role,'password':'Demo@123'})['csrf'];return req
 def test_manual_and_permissions(self):
  a=self.client('admin');d=self.client('doctor');n=self.client('caregiver');d('drug-status',expected=403);n('drug-sync',{},403);d('drug-auto',{'enabled':False},403);n('drug-import',{},403);a('drug-sync',{});a('drug-sync',{},400);self.assertEqual(a('drug-status')['jobs'][0]['state'],'queued')
  with patch.object(dc,'fetch_rxnorm',return_value=records()):self.assertTrue(dj.run_one())
  self.assertEqual(a('drug-status')['jobs'][0]['count'],120);self.assertEqual(a('drug-status')['jobs'][0]['state'],'complete');self.assertEqual(d('drugs?q=Synthetic+ingredient+3')['items'][0]['source'],'RxNorm')
 def test_failure_preserves_and_retries(self):
  a=self.client('admin');a('drug-sync',{});
  with patch.object(dc,'fetch_rxnorm',return_value=records()):dj.run_one()
  a('drug-sync',{});
  with patch.object(dc,'fetch_rxnorm',side_effect=OSError('offline')):dj.run_one()
  s=a('drug-status');self.assertEqual(s['jobs'][0]['state'],'failed');self.assertEqual(s['sync'][0]['count'],120)
  with app.conn() as c:self.assertFalse(dj.schedule(c));self.assertFalse(dj.schedule(c,time.time()+dj.RETRY+1));self.assertTrue(dj.schedule(c,time.time()+dj.REFRESH+1))
 def test_import_validation_and_atomicity(self):
  a=self.client('admin');body={'text':CSV,'format':'csv','release':'Synthetic fixture','accept_license':True,'replace':True};a('drug-import',{**body,'accept_license':False},400);a('drug-import',{**body,'replace':False},400);a('drug-import',body);dj.run_one();self.assertEqual(a('drug-status')['jobs'][0]['state'],'complete');self.assertEqual(a('drugs?q=Synthetic+brand')['items'][0]['code'],'SYN001');a('drug-import',{**body,'text':CSV+CSV.splitlines()[1]+'\n'});dj.run_one();self.assertEqual(a('drug-status')['jobs'][0]['state'],'failed');self.assertEqual(a('drugs?q=Synthetic+brand')['items'][0]['code'],'SYN001');a('drug-import',{**body,'format':'tsv','text':CSV.replace(',','\t')});dj.run_one();self.assertEqual(a('drug-status')['jobs'][0]['state'],'complete');
  with app.conn() as c:self.assertEqual(c.execute("SELECT count(*) FROM drug_jobs WHERE payload!=''").fetchone()[0],0)
 def test_auto_and_interruption(self):
  a=self.client('admin');self.assertTrue(a('drug-status')['auto']);a('drug-auto',{'enabled':False});
  with app.conn() as c:self.assertFalse(dj.schedule(c))
  a('drug-auto',{'enabled':True});
  with app.conn() as c:self.assertTrue(dj.schedule(c));self.assertFalse(dj.schedule(c));c.execute("UPDATE drug_jobs SET state='running'");dj.recover(c);self.assertEqual(dj.status(c)['jobs'][0]['state'],'failed');self.assertFalse(dj.schedule(c));self.assertTrue(dj.schedule(c,time.time()+dj.RETRY+1))
 def test_nonrecycled_ids(self):
  with app.conn() as c:
   dc.replace_source(c,'RxNorm',records(3),'a');old=dc.search(c,'Synthetic ingredient 2')['items'][0]['id'];dc.replace_source(c,'RxNorm',records(1),'b');new=records(1);new[0]=('RxNorm','999','New synthetic','New synthetic','','','','IN',dc.RX_SOURCE,dc.stamp());dc.replace_source(c,'RxNorm',new,'c');self.assertGreater(dc.search(c,'New synthetic')['items'][0]['id'],old);self.assertRaises(ValueError,dc.by_id,c,old)
if __name__=='__main__':unittest.main()
