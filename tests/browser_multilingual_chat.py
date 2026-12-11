"""Mobile browser smoke test using the real local backend and demo records."""
from playwright.sync_api import sync_playwright
import sys, urllib.request, urllib.error, http.cookiejar, base64, tempfile, threading, os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));import app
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
  page.locator('#india-language').select_option('kn');page.locator('#chatform input').wait_for();page.locator('[data-act^="ask:"]').first.click();page.locator('#chatlog .bubble').last.get_by_text('Metformin 500 mg:',exact=False).wait_for();assert 'ಪೂರ್ಣ ದಿನಗಳು' in page.locator('#chatlog .bubble').last.inner_text()
  page.evaluate("setPref('bilingual',true);renderPage()")
  page.locator('#chatform input').fill('किन दवाओं का स्टॉक बढ़ाना है?');page.locator('#chatform button').click();page.locator('#chatlog .bubble').last.get_by_text('English:',exact=False).wait_for();assert 'पूरे दिन' in page.locator('#chatlog .bubble').last.inner_text()
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');assert not errs,errs
  print('PASS: mobile chatbot Kannada suggestions, Hindi detection in Kannada UI, bilingual reply, no overflow or JS errors');b.close()
 server.shutdown();server.server_close()
