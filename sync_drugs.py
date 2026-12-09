"""Operator-only offline catalogue maintenance. Stop application before sync/import."""
import argparse, sys
import app, drug_catalog as dc

def main():
 p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
 sub.add_parser('rxnorm',help='Fetch public RxNorm concepts from NLM')
 i=sub.add_parser('india',help='Import normalized licensed CDCI CSV/TSV'); i.add_argument('file'); i.add_argument('--release',required=True); i.add_argument('--accept-license',action='store_true',required=True)
 sub.add_parser('status'); a=p.parse_args()
 try:
  # Network fetch before writing or locking database. Existing reference catalogue retained on failure.
  if a.cmd=='rxnorm': records=dc.fetch_rxnorm(); source='RxNorm'; release='Live public RxNorm API retrieval'
  elif a.cmd=='india': records=dc.read_india(a.file,a.release); source='CDCI local import'; release=a.release
  app.init()
  with app.conn() as c:
   if a.cmd!='status': dc.replace_source(c,source,records,release); app.audit(c,'Operator','Drug catalogue updated',f'{source}: {len(records)} records; {release}')
   print('Database:',app.DB)
   for r in dc.stats(c)['sources']: print(f"{r['source']}: {r['count']:,} records")
   for r in dc.stats(c)['sync']: print(f"{r['source']} — {r['updated']} — {r['release']}")
 except Exception as e: print('Catalogue update failed; existing data retained:',e,file=sys.stderr); return 1
 return 0
if __name__=='__main__': sys.exit(main())
