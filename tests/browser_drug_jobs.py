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
  b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or None,args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':1000});errs=[];page.on('pageerror',lambda e:errs.append(str(e)));page.expose_function('testFetch',bridge);page.set_content('<html><head><style>'+(ROOT/'static/style.css').read_text()+'</style></head><body><div id="app"></div><div id="toast" role="status"></div><dialog id="modal"></dialog></body></html>');page.evaluate("""()=>{window.fetch=async (path,opt={})=>{const r=await window.testFetch(path,opt);return new Response(Uint8Array.from(atob(r.body),c=>c.charCodeAt(0)),{status:r.status,headers:{'Content-Type':r.type}})}}""");
  for script in ['i18n.js','india.js','community.js','camera.js','app.js']:page.add_script_tag(content=(ROOT/'static'/script).read_text())
  page.get_by_role('button',name='Admin',exact=True).click();page.get_by_role('button',name='Sign in',exact=True).click();page.get_by_role('heading',name='Care overview').wait_for();page.locator('[data-act="go:drugs"]').click();page.locator('#rx-auto').wait_for();page.wait_for_function("!document.querySelector('#rx-sync').disabled");page.screenshot(path=str(ROOT/'screenshots/carebridge-drug-management.png'),full_page=True);page.locator('#rx-auto').uncheck();page.wait_for_function("!document.querySelector('#rx-auto').disabled && !document.querySelector('#rx-auto').checked");page.locator('#rx-sync').click();page.get_by_text('Database maintenance in progress',exact=True).wait_for();assert page.locator('#rx-sync').is_disabled();
  records=[('RxNorm',str(i+100),'Synthetic test ingredient '+str(i),'Synthetic test ingredient '+str(i),'','','','IN',dc.RX_SOURCE,dc.stamp()) for i in range(120)]
  with patch.object(dc,'fetch_rxnorm',return_value=records):dj.run_one()
  page.get_by_text('Catalogue ready',exact=True).wait_for();page.locator('#drugsearch input[name=q]').fill('Synthetic test ingredient 12');page.locator('#drugsearch button').click();page.locator('#drugresults').get_by_text('Synthetic test ingredient 12',exact=True).first.wait_for();assert page.locator('#drugsearch select').locator('option').filter(has_text='RxNorm').count()==1
  page.locator('#drug-import input[name=file]').set_input_files({'name':'fixture.csv','mimeType':'text/csv','buffer':b'code,name,ingredient,strength,form,brand\nSYN-1,Synthetic Indian brand,Synthetic ingredient,5 mg,tablet,Synthetic brand\n'});page.locator('#drug-import input[name=release]').fill('Synthetic UI test');page.locator('#drug-import input[name=license]').check();page.locator('#drug-import input[name=replace]').check();page.locator('#drug-import-submit').click();page.get_by_text('Database maintenance in progress',exact=True).wait_for();dj.run_one();page.get_by_text('Catalogue ready',exact=True).wait_for();page.locator('#drugsearch input[name=q]').fill('Synthetic Indian brand');page.locator('#drugsearch button').click();page.locator('#drugresults').get_by_text('Synthetic Indian brand',exact=True).wait_for();page.locator('#rx-sync').click();page.get_by_text('Database maintenance in progress',exact=True).wait_for();
  with patch.object(dc,'fetch_rxnorm',side_effect=OSError('offline')):dj.run_one()
  page.get_by_text('Update failed — retry available',exact=True).wait_for();assert not page.locator('#rx-sync').is_disabled();assert not errs,errs
  print('PASS admin download, progress, imported search, auto toggle, failure and retry, CSV upload; JS errors:',errs);b.close()
 server.shutdown();server.server_close()
