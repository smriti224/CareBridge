import sys,tempfile,time,statistics,gzip,json
from pathlib import Path
from datetime import timedelta
sys.path.insert(0,sys.argv[1]);import app,drug_catalog as dc
with tempfile.TemporaryDirectory() as tmp:
 app.DB=Path(tmp)/'bench.db';app.init()
 with app.conn() as c:
  # 40k synthetic product records, 54k historical dose rows, not clinical data
  records=[('Synthetic',str(i),f'Fictional Product {i:05d}'+(' BenchmarkNeedle' if i%997==0 else ''),'Fictional ingredient','10 mg','tablet','','Synthetic','',dc.stamp()) for i in range(40000)]
  dc.replace_source(c,'Synthetic',records,'benchmark');
  c.executemany('INSERT OR IGNORE INTO doses(rx_id,day,at,status) VALUES(?,?,?,?)',[(rx,(app.ind.local_date()-timedelta(days=d)).isoformat(),f'{hour:02d}:00','Given') for rx in range(1,8) for d in range(15,400) for hour in range(20)])
  c.commit()
  def measure(fn,n=8):
   fn(); vals=[]
   for _ in range(n):
    t=time.perf_counter();fn();vals.append((time.perf_counter()-t)*1000)
   return round(statistics.median(vals),2)
  print(json.dumps({'products':c.execute('SELECT count(*) FROM drug_catalog').fetchone()[0],'doses':c.execute('SELECT count(*) FROM doses').fetchone()[0],'search_ms':measure(lambda:dc.search(c,'BenchmarkNeedle')),'summary_ms':measure(lambda:app.summaries(c)), 'js_raw_bytes':len((app.ROOT/'static/app.js').read_bytes()),'js_gzip_bytes':len(gzip.compress((app.ROOT/'static/app.js').read_bytes(),compresslevel=5))}))
