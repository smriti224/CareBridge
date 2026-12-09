"""Actual HTTP backend through browser harness; fictional workspace only."""
from playwright.sync_api import sync_playwright
import sys, urllib.request, urllib.error, http.cookiejar, base64, tempfile, threading, os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));import app
with tempfile.TemporaryDirectory() as tmp:
 app.DB=Path(tmp)/'test.db';app.init();server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(server.server_port)
 op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
 def bridge(path,opt):
  try:r=op.open(urllib.request.Request(url+path,data=opt.get('body','').encode() if opt.get('method')=='POST' else None,headers=opt.get('headers',{})))
  except urllib.error.HTTPError as e:r=e
  return {'status':r.status,'body':base64.b64encode(r.read()).decode(),'type':r.headers.get('Content-Type','')}
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':1000});errs=[];page.on('pageerror',lambda e:errs.append(str(e)));page.expose_function('testFetch',bridge);page.set_content('<html><head><style>'+(ROOT/'static/style.css').read_text()+'</style></head><body><div id="app"></div><div id="toast" role="status"></div><dialog id="modal"></dialog></body></html>');page.evaluate("""()=>{window.fetch=async (path,opt={})=>{const r=await window.testFetch(path,opt);return new Response(Uint8Array.from(atob(r.body),c=>c.charCodeAt(0)),{status:r.status,headers:{'Content-Type':r.type}})}}""");
  for script in ['i18n.js','india.js','community.js','camera.js','app.js']:page.add_script_tag(content=(ROOT/'static'/script).read_text())
  page.get_by_role('button',name='Admin',exact=True).click();page.get_by_role('button',name='Sign in',exact=True).click();page.get_by_role('heading',name='Care overview').wait_for();page.screenshot(path=str(ROOT/'screenshots/carebridge-v8-dashboard.png'),full_page=True)
  page.keyboard.press('Control+k');page.locator('#globalQuery').fill('Lakshmi');page.locator('[data-person="1"]').click();assert page.locator('#modal').get_by_role('heading',name='Lakshmi Rao').count()==1;page.locator('#modal [data-act="close"]').click();
  page.locator('.nav [data-act="go:scan"]').click();page.locator('[data-act="sample"]').click();page.locator('#label-extract').click();page.wait_for_function("document.querySelector('#scanform [name=batch]').value==='DEMO550'");assert 'OCR text score' in page.locator('#label-results').inner_text();page.screenshot(path=str(ROOT/'screenshots/carebridge-v8-scanner.png'),full_page=True)
  for nav in ['home','residents','rounds','prescriptions','inventory','drugs','scan','safety','assistant','reports','alerts','handover','care','reconcile','ledger','documents','emar','identity','incidents','audit','settings','india']:
   page.locator('.nav [data-act="go:'+nav+'"]').click();assert page.locator('#content').get_attribute('data-page')==nav
  page.locator('.nav [data-act="go:home"]').click();page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(ROOT/'screenshots/carebridge-v8-mobile.png'),full_page=True);assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');page.locator('.mobile-quick [data-act="go:rounds"]').click();assert page.locator('#content').get_attribute('data-page')=='rounds';assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');page.locator('.mobile-quick [data-act="quickfind"]').click();page.locator('#globalQuery').fill('inventory');page.locator('[data-find="inventory"]').click();assert page.locator('#content').get_attribute('data-page')=='inventory';assert not errs,errs
  print('PASS all 22 pages, global search, OCR confidence, phone navigation, responsive widths; JS errors:',errs);b.close()
 server.shutdown();server.server_close()
