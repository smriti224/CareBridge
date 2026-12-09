"""India-specific facility metadata and fixed IST wall clock. No external data transfer."""
from datetime import datetime, timezone, timedelta
import os,re
IST=timezone(timedelta(hours=5,minutes=30),'IST')
LANGS={'en':'English','hi':'हिन्दी','kn':'ಕನ್ನಡ','ta':'தமிழ்','te':'తెలుగు','mr':'मराठी','bn':'বাংলা','ml':'മലയാളം','gu':'ગુજરાતી'}
STATES=('Andaman and Nicobar Islands','Andhra Pradesh','Arunachal Pradesh','Assam','Bihar','Chandigarh','Chhattisgarh','Dadra and Nagar Haveli and Daman and Diu','Delhi','Goa','Gujarat','Haryana','Himachal Pradesh','Jammu and Kashmir','Jharkhand','Karnataka','Kerala','Ladakh','Lakshadweep','Madhya Pradesh','Maharashtra','Manipur','Meghalaya','Mizoram','Nagaland','Odisha','Puducherry','Punjab','Rajasthan','Sikkim','Tamil Nadu','Telangana','Tripura','Uttar Pradesh','Uttarakhand','West Bengal')
def local_now(): return datetime.now(IST).replace(tzinfo=None)
def local_date(): return local_now().date()
def migrate(c):
 c.execute("CREATE TABLE IF NOT EXISTS india_facility(id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT '', district TEXT NOT NULL DEFAULT '', pin TEXT NOT NULL DEFAULT '', language TEXT NOT NULL DEFAULT 'en', privacy_contact TEXT NOT NULL DEFAULT '', emergency_contact TEXT NOT NULL DEFAULT '', clock TEXT NOT NULL DEFAULT 'Asia/Kolkata')")
 existing=c.execute('SELECT 1 FROM india_facility').fetchone()
 if not existing and os.getenv('CAREBRIDGE_MODE')=='pilot' and c.execute('SELECT 1 FROM users LIMIT 1').fetchone() and os.getenv('CAREBRIDGE_CONFIRM_LEGACY_IST')!='1':
  raise RuntimeError('Existing pilot database: confirm old timestamps were IST before setting CAREBRIDGE_CONFIRM_LEGACY_IST=1. Do not reinterpret non-IST records.')
 c.execute('INSERT OR IGNORE INTO india_facility(id) VALUES(1)')
 cols={r[1] for r in c.execute('PRAGMA table_info(residents)')}
 for key in ('preferred_language','communication_note','care_preferences','daily_routine','assistance_preferences','preferences_updated_by','preferences_updated_at'):
  if key not in cols: c.execute(f"ALTER TABLE residents ADD COLUMN {key} TEXT NOT NULL DEFAULT ''")
 if 'preferences_revision' not in cols: c.execute("ALTER TABLE residents ADD COLUMN preferences_revision INTEGER NOT NULL DEFAULT 0")

def extras(c):
 return {'india':dict(c.execute('SELECT * FROM india_facility WHERE id=1').fetchone()),'india_states':list(STATES),'india_languages':LANGS}
def action(c,u,path,b):
 if path not in ('/india_facility','/resident_language','/resident_preferences'): return None
 import app as a
 if path=='/resident_preferences':
  a.require(u['role'] in ('admin','doctor','caregiver'),'Staff access required')
  limits={'preferred_language':80,'communication_note':500,'care_preferences':1000,'daily_routine':1000,'assistance_preferences':1000}
  a.require(set(b)==set(limits)|{'resident_id','revision'},'Only resident preference fields may be edited; submit all fields')
  rid=a.integer(b,'resident_id',1,10**9); rev=a.integer(b,'revision',0,10**9)
  old=a.one(c,'SELECT * FROM residents WHERE id=?',(rid,)); a.require(old,'Resident not found')
  a.require(old['preferences_revision']==rev,'Preferences have changed since you opened this form. Close it, refresh, and review the latest values before editing again.')
  vals={k:a.field(b,k,n,True) for k,n in limits.items() if isinstance(b[k],str)}
  a.require(len(vals)==len(limits),'Preferences must be text')
  changed=[k for k in limits if vals[k]!=old[k]]
  if not changed: return {'message':'No changes to save'}
  cur=c.execute('UPDATE residents SET preferred_language=?,communication_note=?,care_preferences=?,daily_routine=?,assistance_preferences=?,preferences_updated_by=?,preferences_updated_at=?,preferences_revision=preferences_revision+1 WHERE id=? AND preferences_revision=?',(*vals.values(),u['username'],a.now(),rid,rev))
  a.require(cur.rowcount==1,'Preferences changed. Refresh and try again.')
  a.audit(c,u['username'],'Resident preferences updated',f'Resident {rid}: '+', '.join(changed))
  return {'message':'Care preferences saved'}
 a.require(u['role']=='admin','Only administrators may change facility or resident communication settings')
 if path=='/india_facility':
  name=a.field(b,'name',150); state=a.field(b,'state',100); district=a.field(b,'district',100); pin=a.field(b,'pin',6); lang=a.field(b,'language',5); privacy=a.field(b,'privacy_contact',200,True); emergency=a.field(b,'emergency_contact',200,True)
  a.require(state in STATES,'Select an Indian state or union territory'); a.require(bool(re.fullmatch('[1-9][0-9]{5}',pin)),'Enter a valid six-digit PIN format'); a.require(lang in LANGS,'Unsupported interface language')
  c.execute('UPDATE india_facility SET name=?,state=?,district=?,pin=?,language=?,privacy_contact=?,emergency_contact=? WHERE id=1',(name,state,district,pin,lang,privacy,emergency)); a.audit(c,u['username'],'India facility settings','Facility and contact metadata updated'); return {'message':'Facility settings saved'}
 rid=a.integer(b,'resident_id',1,10**9); lang=a.field(b,'language',80); note=a.field(b,'note',500,True); a.require(a.one(c,'SELECT id FROM residents WHERE id=?',(rid,)),'Resident not found'); c.execute('UPDATE residents SET preferred_language=?,communication_note=?,preferences_updated_by=?,preferences_updated_at=?,preferences_revision=preferences_revision+1 WHERE id=?',(lang,note,u['username'],a.now(),rid)); a.audit(c,u['username'],'Resident communication updated',f'Resident {rid}'); return {'message':'Communication preferences saved'}
