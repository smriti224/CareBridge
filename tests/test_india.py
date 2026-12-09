import os,sys,tempfile,unittest,sqlite3
from datetime import datetime,timezone,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app, india
class IndiaTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.old=app.DB;self.env=os.environ.copy();os.environ['CAREBRIDGE_MODE']='demo';app.DB=Path(self.tmp.name)/'india.db';app.init()
 def tearDown(self):
  app.DB=self.old;os.environ.clear();os.environ.update(self.env);self.tmp.cleanup()
 def test_clock_independent_of_host_timezone(self):
  expected=datetime.now(timezone(timedelta(hours=5,minutes=30))).replace(tzinfo=None)
  self.assertLess(abs((india.local_now()-expected).total_seconds()),2);self.assertEqual(app.today(),expected.date().isoformat())
 def test_facility_permissions_and_validation(self):
  self.assertEqual(len(india.STATES),36);self.assertEqual(len(india.LANGS),9)
  b={'name':'ಆರೈಕೆ ಕೇಂದ್ರ','state':'Karnataka','district':'Bengaluru','pin':'560001','language':'kn','privacy_contact':'Contact the facility','emergency_contact':'Facility nurse'}
  with app.conn() as c:
   self.assertRaises(ValueError,app.mutate,c,{'role':'caregiver','username':'caregiver'},'/india_facility',b)
   for bad in [{'pin':'000000'},{'language':'zz'},{'state':'Other'}]:self.assertRaises(ValueError,app.mutate,c,{'role':'admin','username':'admin'},'/india_facility',{**b,**bad})
   app.mutate(c,{'role':'admin','username':'admin'},'/india_facility',b)
  with app.conn() as c:
   s=india.extras(c)['india'];self.assertEqual(s['name'],b['name']);self.assertEqual(s['language'],'kn')
 def test_resident_communication_preserves_unicode(self):
  b={'resident_id':1,'language':'ਪੰਜਾਬੀ','note':'ਪੰਜਾਬੀ ਵਿੱਚ ਗੱਲ ਕਰੋ'}
  with app.conn() as c:
   self.assertRaises(ValueError,app.mutate,c,{'role':'doctor','username':'doctor'},'/resident_language',b)
   app.mutate(c,{'role':'admin','username':'admin'},'/resident_language',b)
  with app.conn() as c:
   r=app.one(c,'SELECT * FROM residents WHERE id=1');self.assertEqual(r['preferred_language'],b['language']);self.assertEqual(r['communication_note'],b['note']);self.assertEqual(r['allergies'],'Penicillin')
 def test_legacy_pilot_requires_clock_confirmation(self):
  with app.conn() as c:c.execute('DROP TABLE india_facility')
  os.environ['CAREBRIDGE_MODE']='pilot';os.environ.pop('CAREBRIDGE_CONFIRM_LEGACY_IST',None)
  with app.conn() as c:self.assertRaises(RuntimeError,india.migrate,c)
  os.environ['CAREBRIDGE_CONFIRM_LEGACY_IST']='1'
  with app.conn() as c:india.migrate(c);self.assertEqual(india.extras(c)['india']['clock'],'Asia/Kolkata')
