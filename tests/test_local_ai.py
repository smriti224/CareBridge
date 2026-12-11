"""End-to-end API tests with a simulated Ollama server; no model download required."""
import json, threading, unittest, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from test_multilingual_chat import MultilingualChatTests
import app, local_ai

class FakeOllama(BaseHTTPRequestHandler):
 calls=[]; model=True; empty=False; block=None
 def log_message(self,*args): pass
 def send_json(self,b):
  raw=json.dumps(b).encode();self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 def do_GET(self):
  self.send_json({'models':[{'name':local_ai.MODEL}] if self.model else []})
 def do_POST(self):
  b=json.loads(self.rfile.read(int(self.headers['Content-Length'])));type(self).calls.append(b)
  if self.block: self.block[0].set();self.block[1].wait(5)
  self.send_json({'message':{'content':'' if self.empty else 'Simulated generated answer.'}})

class LocalAITests(unittest.TestCase):
 setUpClass=classmethod(MultilingualChatTests.setUpClass.__func__)
 tearDownClass=classmethod(MultilingualChatTests.tearDownClass.__func__)
 client=MultilingualChatTests.client
 def setUp(self):
  FakeOllama.calls=[];FakeOllama.model=True;FakeOllama.empty=False;FakeOllama.block=None
  self.model=ThreadingHTTPServer(('127.0.0.1',0),FakeOllama);threading.Thread(target=self.model.serve_forever,daemon=True).start()
  self.p=patch.object(local_ai,'BASE','http://127.0.0.1:'+str(self.model.server_port));self.p.start()
 def tearDown(self):
  self.p.stop();self.model.shutdown();self.model.server_close()
 def test_grounded_facility_and_read_only(self):
  req=self.client('caregiver')
  with app.conn() as c: before=app.rows(c,'SELECT * FROM doses ORDER BY id')
  r=req('chat-ai',{'question':'Summarize the handover','model':'remote:cloud','url':'https://bad.invalid'})
  self.assertEqual(r['engine'],'ollama');self.assertIn('Metformin 500 mg | usable units: 16',r['sources']);self.assertNotIn('Lakshmi Rao',r['sources'])
  payload=FakeOllama.calls[-1];self.assertEqual(payload['model'],'gemma3:4b');self.assertFalse(payload['stream']);self.assertNotIn('tools',payload);self.assertIn(r['sources'],payload['messages'][1]['content'].replace('\\n','\n'))
  with app.conn() as c: self.assertEqual(before,app.rows(c,'SELECT * FROM doses ORDER BY id'))
 def test_resident_scope_and_followup(self):
  req=self.client('doctor');r=req('chat-ai',{'question':'ಇಂದು ಔಷಧಿ ವೇಳಾಪಟ್ಟಿ ಏನು?','resident_id':1,'previous_question':'Summarize the last seven days','bilingual':True})
  self.assertEqual(r['language'],'kn');self.assertIn('Lakshmi Rao',r['sources']);self.assertNotIn('Ramesh Iyer',r['sources']);self.assertNotIn('Stock:',r['sources'])
  payload=FakeOllama.calls[-1];self.assertIn('Kannada and then English',payload['messages'][0]['content']);self.assertIn('Summarize the last seven days',payload['messages'][1]['content'])
  req('chat-ai',{'question':'summary','resident_id':999999},400)
 def test_fallback_missing_model_empty_and_offline(self):
  req=self.client('admin');FakeOllama.model=False;r=req('chat-ai',{'question':'stock'});self.assertEqual(r['reason'],'model_missing');self.assertIn('Metformin',r['sources']);self.assertFalse(FakeOllama.calls)
  FakeOllama.model=True;FakeOllama.empty=True;self.assertEqual(req('chat-ai',{'question':'stock'})['reason'],'empty')
  with patch.object(local_ai,'request',side_effect=OSError):self.assertEqual(req('chat-ai',{'question':'stock'})['reason'],'unavailable')
  self.assertEqual(req('chat',{'question':'stock'})['intent'],'stock')
 def test_access_and_clinical(self):
  self.client('family')('chat-ai',{'question':'stock'},403)
  req=self.client('doctor');r=req('chat-ai',{'question':'Should I give aspirin?','resident_id':1});self.assertEqual(r['reason'],'clinical');self.assertFalse(FakeOllama.calls);self.assertEqual(r['sources'],'')
  with patch.object(app.ops,'pilot',return_value=True):req('chat-ai',{'question':'stock'},403)
  self.assertFalse(FakeOllama.calls)
  try:urllib.request.urlopen(urllib.request.Request(self.url+'/api/chat-ai',data=b'{"question":"stock"}',headers={'Content-Type':'application/json'}))
  except urllib.error.HTTPError as e:self.assertEqual(e.code,401)
  else:self.fail('unauthenticated access succeeded')
 def test_busy_and_lock_release(self):
  req=self.client('doctor');other=self.client('caregiver');started=threading.Event();release=threading.Event();FakeOllama.block=(started,release);result=[]
  t=threading.Thread(target=lambda:result.append(req('chat-ai',{'question':'stock'})));t.start()
  try:
   self.assertTrue(started.wait(3));self.assertEqual(other('chat',{'question':'stock'})['intent'],'stock');self.assertEqual(other('chat-ai',{'question':'stock'})['reason'],'busy')
  finally:release.set();t.join(8)
  self.assertEqual(result[0]['engine'],'ollama')

# Do not expose imported test class to unittest discovery a second time.
del MultilingualChatTests
if __name__=='__main__':unittest.main()
