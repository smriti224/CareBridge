"""Mobile browser smoke test using the real local backend and demo records."""
from playwright.sync_api import sync_playwright
import sys, urllib.request, urllib.error, http.cookiejar, base64, tempfile, threading, os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));import app, local_ai
from unittest.mock import patch
with tempfile.TemporaryDirectory() as tmp:
 app.DB=Path(tmp)/'chat.db';app.init();server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(server.server_port)
 op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
 def bridge(path,opt):
  try:r=op.open(urllib.request.Request(url+path,data=opt.get('body','').encode() if opt.get('method')=='POST' else None,headers=opt.get('headers',{})))
  except urllib.error.HTTPError as e:r=e
  return {'status':r.status,'body':base64.b64encode(r.read()).decode(),'type':r.headers.get('Content-Type','')}
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':390,'height':844});errs=[];page.on('pageerror',lambda e:errs.append(str(e)));page.expose_function('testFetch',bridge)
  page.set_content('<html><head><style>'+(ROOT/'static/style.css').read_text()+'</style></head><body><div id="app"></div><div id="toast" role="status"></div><dialog id="modal"></dialog></body></html>');page.evaluate("""()=>{const storage=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)}});window.fetch=async (path,opt={})=>{const r=await window.testFetch(path,opt);return new Response(Uint8Array.from(atob(r.body),c=>c.charCodeAt(0)),{status:r.status,headers:{'Content-Type':r.type}})}}""")
  for script in ['i18n.js','india.js','community.js','camera.js','app.js']:page.add_script_tag(content=(ROOT/'static'/script).read_text())
  page.get_by_role('button',name='Caregiver',exact=True).click();page.get_by_role('button',name='Sign in',exact=True).click();page.get_by_role('heading',name='Care overview').wait_for();page.evaluate("go('assistant')")
  def fake_request(path,payload=None,timeout=3):
   if path=='/api/tags':return {'models':[{'name':local_ai.MODEL}]}
   return {'message':{'content':'Simulated local answer.'}}
  with patch.object(local_ai,'request',side_effect=fake_request):
   page.locator('#chatmode').select_option('ai');page.locator('#chatresident').select_option('1')
   page.locator('#chatform input').fill('Summarize this resident');page.locator('#chatform button').click()
   page.get_by_text('Simulated local answer.',exact=False).wait_for();page.locator('#chatlog details summary').click()
   assert 'Lakshmi Rao' in page.locator('#chatlog details').inner_text();assert 'Ramesh Iyer' not in page.locator('#chatlog details').inner_text()
   page.locator('#chatform input').fill('What about today?');page.locator('#chatform button').click();page.wait_for_function("document.querySelectorAll('#chatlog details').length===2")
   page.locator('#chatresident').select_option('0');assert page.locator('#chatlog details').count()==0
  with patch.object(local_ai,'request',side_effect=OSError):
   page.locator('#chatform input').fill('Which medicines need restocking?');page.locator('#chatform button').click()
   page.get_by_text('Standard data fallback',exact=False).wait_for();assert 'Metformin' in page.locator('#chatlog .bubble').last.inner_text()
  page.locator('#chatmode').select_option('standard');page.locator('#chatform input').fill('Which medicines need restocking?');page.locator('#chatform button').click();page.get_by_text('Metformin 500 mg:',exact=False).wait_for()
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');assert not errs,errs
  print('PASS: mobile AI mode, scoped sources, follow-up, scope reset, fallback, standard mode, no overflow or JS errors');b.close()
 server.shutdown();server.server_close()
