"""Offline restore to a NEW database path. Stop the server before switching databases."""
import argparse, os, sqlite3
from pathlib import Path
from contextlib import closing
from cryptography.fernet import Fernet
p=argparse.ArgumentParser(description=__doc__); p.add_argument('encrypted'); p.add_argument('destination'); args=p.parse_args(); target=Path(args.destination)
if target.exists(): p.error('Destination already exists. Choose a new file; existing databases are never overwritten.')
key=os.environ.get('CAREBRIDGE_BACKUP_KEY')
if not key: p.error('Set CAREBRIDGE_BACKUP_KEY to the original encryption key.')
data=Fernet(key.encode()).decrypt(Path(args.encrypted).read_bytes()); target.parent.mkdir(parents=True,exist_ok=True)
try:
 with target.open('xb') as out: out.write(data)
except FileExistsError: p.error('Destination already exists.')
try:
 with closing(sqlite3.connect(target)) as c:
  if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('SQLite integrity check failed')
  print('Restored and verified:',target,'mode:',c.execute('SELECT mode FROM workspace').fetchone()[0])
except Exception:
 target.unlink(missing_ok=True); raise
