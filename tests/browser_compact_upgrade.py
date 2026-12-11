"""Desktop/mobile compact navigation smoke test with the real demo backend."""
from playwright.sync_api import sync_playwright
import sys, urllib.request, urllib.error, http.cookiejar, base64, tempfile, threading, os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));import app
with tempfile.TemporaryDirectory() as tmp:
 app.DB=Path(tmp)/'demo.db';app.init();server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(server.server_port)
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':900});errs=[];page.set_default_timeout(5000);page.on('pageerror',lambda e:errs.append(str(e)))
  op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
  def bridge(path,opt):
   try:r=op.open(urllib.request.Request(url+path,data=opt.get('body','').encode() if opt.get('method')=='POST' else None,headers=opt.get('headers',{})))
   except urllib.error.HTTPError as e:r=e
   return {'status':r.status,'body':base64.b64encode(r.read()).decode(),'type':r.headers.get('Content-Type','')}
  page.expose_function('testFetch',bridge)
  page.set_content('<html><head><style>'+(ROOT/'static/style.css').read_text()+'</style></head><body><div id="app"></div><div id="toast" role="status"></div><dialog id="modal"></dialog></body></html>');page.evaluate("""()=>{const storage=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)}});window.fetch=async (path,opt={})=>{const r=await window.testFetch(path,opt);return new Response(Uint8Array.from(atob(r.body),c=>c.charCodeAt(0)),{status:r.status,headers:{'Content-Type':r.type}})}}""")
  for script in ['i18n.js','india.js','community.js','camera.js','app.js']:page.add_script_tag(content=(ROOT/'static'/script).read_text())
  page.get_by_role('button',name='Doctor',exact=True).click();page.get_by_role('button',name='Sign in',exact=True).click();page.get_by_role('heading',name='Care overview').wait_for()
  assert not page.locator('#more-navigation').evaluate('(e)=>e.open');assert page.locator('.side .nav button:visible').count()==8
  if os.getenv('CB_SCREENSHOT'):page.screenshot(path=os.environ['CB_SCREENSHOT'])
  page.locator('#more-navigation summary').click();assert page.locator('#more-navigation').evaluate('(e)=>e.open')
  page.locator('.side button[data-act="go:drugs"]').click();page.get_by_role('heading',name='Drug catalogue').wait_for();assert page.locator('#more-navigation').evaluate('(e)=>e.open')
  page.locator('.side button[data-act="go:assistant"]').click();page.locator('#chatmode').select_option('ai');page.locator('#chatresident').select_option('1');assert page.locator('#chatdocs').is_visible();assert not page.locator('#chatdocs').is_checked();page.locator('#chatdocs').check();page.locator('#chatresident').select_option('0');assert page.locator('#chatdocs').count()==0
  page.set_viewport_size({'width':390,'height':844});page.evaluate("go('home');moreNavOpen=false;renderPage()")
  page.locator('[data-act="menu"]').click();assert page.locator('#more-navigation summary').is_visible();assert not page.locator('#more-navigation').evaluate('(e)=>e.open');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  assert not errs,errs
  print('PASS: compact desktop and mobile navigation, hidden tool access, PDF opt-in and scope reset, no overflow/JS errors');b.close()
 server.shutdown();server.server_close()
