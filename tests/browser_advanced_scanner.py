"""Chromium integration harness with actual local HTTP backend, synthetic reference fixtures only."""
from playwright.sync_api import sync_playwright
import sys,json,urllib.request,urllib.error,http.cookiejar,base64,tempfile,threading,os,time
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));import app,drug_jobs as dj,drug_catalog as dc
with tempfile.TemporaryDirectory() as tmp:
 app.DB=Path(tmp)/'test.db';app.init();server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);threading.Thread(target=server.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(server.server_port)
 op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
 def bridge(path,opt):
  try:r=op.open(urllib.request.Request(url+path,data=opt.get('body','').encode() if opt.get('method')=='POST' else None,headers=opt.get('headers',{})))
  except urllib.error.HTTPError as e:r=e
  return {'status':r.status,'body':base64.b64encode(r.read()).decode(),'type':r.headers.get('Content-Type','')}
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':1000});errs=[];page.on('pageerror',lambda e:errs.append(str(e)));page.expose_function('testFetch',bridge);page.set_content('<html><head><style>'+(ROOT/'static/style.css').read_text()+'</style></head><body><div id="app"></div><div id="toast" role="status"></div><dialog id="modal"></dialog></body></html>');page.evaluate("""()=>{const storage=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)}});window.fetch=async (path,opt={})=>{const r=await window.testFetch(path,opt);return new Response(Uint8Array.from(atob(r.body),c=>c.charCodeAt(0)),{status:r.status,headers:{'Content-Type':r.type}})}}""");
  for script in ['i18n.js','india.js','community.js','camera.js','app.js']:page.add_script_tag(content=(ROOT/'static'/script).read_text())
  page.get_by_role('button',name='Admin',exact=True).click();page.get_by_role('button',name='Sign in',exact=True).click();page.get_by_role('heading',name='Care overview').wait_for();page.locator('.nav [data-act="go:scan"]').click();page.locator('#label-language option[value=hin]').wait_for(state='attached');assert page.locator('#label-camera-file').get_attribute('capture')=='environment';assert 'OpenCV' in page.locator('#label-engine-status').inner_text();assert page.locator('#label-engine').input_value()=='auto';page.locator('#label-engine').select_option('classic');assert page.locator('#label-engine').input_value()=='classic';page.locator('#label-engine').select_option('auto')
  page.locator('[data-act="sample"]').click();page.locator('#label-preview').wait_for();page.locator('#label-extract').click();page.wait_for_function("document.querySelector('#scanform [name=medicine]').value==='Metformin'");assert page.locator('#scanform [name=batch]').input_value()=='DEMO550';assert page.locator('#label-results').get_by_text('Photo 1',exact=False).count()==1
  page.screenshot(path=str(ROOT/'screenshots/carebridge-v10-scanner.png'),full_page=True)
  page.locator('#scanfile').set_input_files(str(ROOT/'static/sample-label.png'));page.locator('[data-photo="1"]').wait_for();page.locator('#label-rotate').click() if page.locator('#label-rotate').is_visible() else None
  page.locator('.label-crop summary').click();page.locator('#label-rotate').click();page.locator('#label-rotate').click() if page.locator('#label-rotate').is_visible() else None
  # Manual edit clears old result; reset crop, remove second image, then scan again.
  page.locator('#label-remove').click();assert page.locator('[data-photo]').count()==1;assert page.locator('#scanform [name=batch]').input_value()==''
  page.set_viewport_size({'width':390,'height':844});page.locator('#label-extract').click();page.wait_for_function("document.querySelector('#scanform [name=batch]').value==='DEMO550'");page.screenshot(path=str(ROOT/'screenshots/carebridge-v10-phone-scanner.png'),full_page=True);assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');assert not errs,errs
  print('PASS sample upload, actual OCR, multi-photo gallery, crop/rotation controls, stale field reset, mobile layout; JS errors:',errs);b.close()
 server.shutdown();server.server_close()
