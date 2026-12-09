import base64, gzip, json, os, sqlite3, sys, tempfile, threading, unittest, urllib.request, urllib.error, http.cookiejar
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));import app,drug_catalog as dc
from datetime import timedelta
class PerformanceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.old=app.DB;app.DB=Path(self.tmp.name)/'test.db';app.init()
 def tearDown(self):
  app.DB=self.old;self.tmp.cleanup()
 def test_summary_parity_and_history_index(self):
  with app.conn() as c:
   self.assertEqual(c.execute('PRAGMA journal_mode').fetchone()[0],'wal')
   for days in (1,7,30):
    start=(app.ind.local_date()-timedelta(days=days-1)).isoformat(); ds=app.dose_rows(c)
    for x in app.summaries(c,days):
     hist=[d for d in ds if d['resident_id']==x['id'] and start<=d['day']<=app.today() and (d['status'] in ('Given','Missed','Refused') or app.overdue(d))]
     self.assertEqual(x['total'],len(hist));self.assertEqual(x['counts'],{s:sum(d['status']==s for d in hist) for s in ['Given','Missed','Refused','Pending']})
 def test_search_index_update_delete_and_fallback(self):
  with app.conn() as c:
   if not c.execute("SELECT 1 FROM sqlite_master WHERE name='drug_fts_insert'").fetchone():self.skipTest('FTS unavailable')
   rec=lambda name:('Synthetic','1',name,'TestIngredient','10 mg','tablet','','Synthetic','',dc.stamp())
   dc.replace_source(c,'Synthetic',[rec('SyntheticAlpha')],'v1');self.assertEqual(dc.search(c,'Alpha')['items'][0]['name'],'SyntheticAlpha');dc.replace_source(c,'Synthetic',[rec('SyntheticBeta')],'v2');self.assertFalse(dc.search(c,'Alpha')['items']);self.assertEqual(dc.search(c,'Beta')['items'][0]['name'],'SyntheticBeta');
   expected={q:dc.search(c,q) for q in ['met','formin','500 mg','Dolo','%','_','6809','aspirin','zzzz']};c.execute('DROP TRIGGER drug_fts_insert');self.assertEqual(expected,{q:dc.search(c,q) for q in expected})
 def test_static_gzip_and_history_access(self):
  server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(server.server_port)
  try:
   with urllib.request.urlopen(urllib.request.Request(url+'/app.js',headers={'Accept-Encoding':'gzip'})) as r:self.assertEqual(r.headers['Content-Encoding'],'gzip');self.assertEqual(gzip.decompress(r.read()),(app.ROOT/'static/app.js').read_bytes())
   with urllib.request.urlopen(urllib.request.Request(url+'/app.js',headers={'Accept-Encoding':'gzip;q=0'})) as r:self.assertIsNone(r.headers.get('Content-Encoding'))
   with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(url+'/api/dose-history');self.assertEqual(e.exception.code,401)
   op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()));op.open(urllib.request.Request(url+'/api/login',data=json.dumps({'username':'caregiver','password':'Demo@123'}).encode(),headers={'Content-Type':'application/json'})).close()
   with op.open(url+'/api/dose-history?limit=2') as r:a=json.load(r)
   with op.open(url+'/api/dose-history?limit=2&offset=2') as r:b=json.load(r)
   self.assertEqual(len(a['items']),2);self.assertTrue(a['more']);self.assertFalse({x['id'] for x in a['items']}&{x['id'] for x in b['items']})
  finally:server.shutdown();server.server_close()
 def test_ocr_score(self):
  if not app.ocr_path():self.skipTest('OCR unavailable')
  raw=(app.ROOT/'static/sample-label.png').read_bytes();r=app.scan({'image':base64.b64encode(raw).decode()});self.assertEqual(r['batch'],'DEMO550');self.assertTrue(0<=r['photos'][0]['word_confidence']<=100)
