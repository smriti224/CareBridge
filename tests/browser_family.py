"""Browser integration using a fetch bridge to a real HTTP backend; no native network navigation."""
import sys, os, tempfile, threading, urllib.request, urllib.error, http.cookiejar
from pathlib import Path
from datetime import datetime
from unittest.mock import patch
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT)); import app
with tempfile.TemporaryDirectory() as tmp:
 app.DB=Path(tmp)/'test.db';app.init();server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(server.server_port)
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox']);context=browser.new_context(viewport={'width':1440,'height':1000},accept_downloads=True);page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
  import base64
  def bridge(path,opt):
   try:r=op.open(urllib.request.Request(url+path,data=opt.get('body','').encode() if opt.get('method')=='POST' else None,headers=opt.get('headers',{})))
   except urllib.error.HTTPError as e:r=e
   return {'status':r.status,'body':base64.b64encode(r.read()).decode(),'type':r.headers.get('Content-Type','')}
  page.expose_function('testFetch',bridge)
  page.set_content('<html><head><style>'+(ROOT/'static/style.css').read_text()+'</style></head><body><div id="app"></div><div id="toast" role="status"></div><dialog id="modal"></dialog></body></html>')
  page.evaluate("""()=>{const storage=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)}});window.fetch=async(path,opt={})=>{const r=await window.testFetch(path,opt);return new Response(Uint8Array.from(atob(r.body),c=>c.charCodeAt(0)),{status:r.status,headers:{'Content-Type':r.type}})}}""")
  with patch.object(app.ind,'local_now',return_value=datetime.fromisoformat(app.today()+'T08:00:00+05:30')):
   for script in ['i18n.js','india.js','community.js','camera.js','app.js']:page.add_script_tag(content=(ROOT/'static'/script).read_text())
   page.get_by_role('button',name='Admin',exact=True).click();page.get_by_role('button',name='Sign in',exact=True).click();page.get_by_role('heading',name='Care overview').wait_for();assert page.locator('.due-item').count()>0;assert 'Due now' in page.locator('.due-panel').inner_text();page.screenshot(path=str(ROOT/'screenshots/carebridge-v9-dashboard.png'),full_page=True)
   page.locator('.notice-trigger').click();page.get_by_role('heading',name='Notification centre',exact=True).wait_for();page.get_by_role('heading',name='Active notifications').wait_for();page.screenshot(path=str(ROOT/'screenshots/carebridge-v9-notifications.png'),full_page=True)
   page.locator('.nav [data-act="go:reports"]').click();page.get_by_role('heading',name='Download reports').wait_for();assert page.locator('#reportdownload select').input_value()=='all'
   with page.expect_download() as d:page.get_by_role('button',name='Download PDF',exact=True).click()
   assert Path(d.value.path()).read_bytes().startswith(b'%PDF')
   with page.expect_download() as d:page.get_by_role('button',name='Download Excel',exact=True).click()
   assert Path(d.value.path()).read_bytes().startswith(b'PK')
   page.locator('.nav [data-act="go:settings"]').click();page.get_by_role('heading',name='Family access').wait_for();page.get_by_role('button',name='Grant access',exact=True).click();assert page.locator('#modalform select[name=username]').input_value()=='family';page.locator('#modal .close').click()
   page.locator('.nav [data-act="go:home"]').click();page.locator('.display-trigger').click();page.get_by_role('button',name='Dark mode',exact=True).click();assert page.locator('html').get_attribute('data-dark')=='on';page.screenshot(path=str(ROOT/'screenshots/carebridge-v9-dark.png'),full_page=True)
   page.locator('.display-trigger').click();page.get_by_role('button',name='Light mode',exact=True).click();page.locator('#india-language').select_option('hi');page.locator('.display-trigger').click();page.locator('[data-act="display:bilingual"]').click();assert '(Overview)' in page.locator('.nav [data-act="go:home"]').inner_text();page.screenshot(path=str(ROOT/'screenshots/carebridge-v9-bilingual.png'),full_page=True);page.locator('#india-language').select_option('en')
   page.locator('.sidefoot [data-act="logout"]').click();page.get_by_role('button',name='Family',exact=True).click();page.get_by_role('button',name='Sign in',exact=True).click();page.get_by_role('heading',name='Family portal',exact=True).wait_for();assert 'Lakshmi Rao' in page.locator('.family-content').inner_text();assert 'Ramesh Iyer' not in page.locator('.family-content').inner_text();assert page.locator('#reportdownload select option').count()==1;assert page.locator('.nav').count()==0;page.screenshot(path=str(ROOT/'screenshots/carebridge-v9-family.png'),full_page=True)
   with page.expect_download() as d:page.get_by_role('button',name='Download Excel',exact=True).click()
   assert Path(d.value.path()).read_bytes().startswith(b'PK');page.locator('[data-act="logout"]').click();page.get_by_role('button',name='Caregiver',exact=True).click();page.get_by_role('button',name='Sign in',exact=True).click();page.get_by_role('heading',name='Care overview').wait_for();page.locator('.display-trigger').click();page.locator('[data-act="display:simple"]').click();assert page.locator('html').get_attribute('data-simple')=='on';assert page.locator('.nav [data-act="go:drugs"]').count()==0;page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');page.screenshot(path=str(ROOT/'screenshots/carebridge-v9-caregiver-mobile.png'),full_page=True);page.locator('#content [data-act="display:simple"]').click();assert page.locator('html').get_attribute('data-simple')=='off';assert not errors,errors
   print('PASS: staff and family reports, notification centre, dark mode, bilingual display, simplified caregiver mode, mobile width; JS errors:',errors)
  browser.close()
 server.shutdown();server.server_close()
