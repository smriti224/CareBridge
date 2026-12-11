"""Local multilingual operational lookup. No translation API, LLM, or clinical inference."""
import json
import re
import unicodedata
from datetime import timedelta
from pathlib import Path

PACKS = json.loads(Path(__file__).with_name('chat_languages.json').read_text(encoding='utf-8'))
SCRIPTS = {'kn':(0x0C80,0x0CFF), 'ta':(0x0B80,0x0BFF), 'te':(0x0C00,0x0C7F),
           'ml':(0x0D00,0x0D7F), 'bn':(0x0980,0x09FF), 'gu':(0x0A80,0x0AFF)}
HIGH = {'en':'high','hi':'अधिक','kn':'ಹೆಚ್ಚ','ta':'அதிக','te':'అధిక','ml':'ഉയർന്ന','mr':'जास्त','bn':'বেশি','gu':'વધુ'}
NO_HIGH = {'en':'No resident currently has a high documented gap rate.', 'hi':'अभी किसी निवासी का दर्ज खुराक अंतर उच्च नहीं है।', 'kn':'ಪ್ರಸ್ತುತ ಯಾವುದೇ ನಿವಾಸಿಗೆ ದಾಖಲಾದ ಡೋಸ್ ಅಂತರ ಹೆಚ್ಚು ಇಲ್ಲ.', 'ta':'தற்போது எந்த குடியிருப்பாளருக்கும் அதிக பதிவான அளவு இடைவெளி இல்லை.', 'te':'ప్రస్తుతం ఏ నివాసికీ నమోదైన మోతాదు అంతరం అధికంగా లేదు.', 'ml':'നിലവിൽ ഒരു താമസക്കാരനും ഉയർന്ന രേഖപ്പെടുത്തിയ ഡോസ് വിടവില്ല.', 'mr':'सध्या कोणत्याही रहिवाशाची नोंदवलेली मात्रा तफावत जास्त नाही.', 'bn':'বর্তমানে কোনো বাসিন্দার নথিভুক্ত ডোজের ঘাটতি বেশি নয়।', 'gu':'હાલ કોઈ રહેવાસીનો નોંધાયેલ ડોઝનો તફાવત વધુ નથી.'}

def normalize(text):
    text=unicodedata.normalize('NFKC',text).casefold()
    return ' '.join(text.replace('\u200c','').replace('\u200d','').replace('’',"'").split())

def contains(q,term):
    term=normalize(term)
    if term.isascii():
        if term=='diagnos': return bool(re.search(r'\bdiagnos\w*',q))
        return bool(re.search(r'(?<![a-z0-9])'+re.escape(term)+r'(?![a-z0-9])',q))
    return term in q

def detect(q, preferred):
    preferred=preferred if preferred in PACKS else 'en'
    counts={k:sum(lo<=ord(ch)<=hi for ch in q) for k,(lo,hi) in SCRIPTS.items()}
    dev=sum(0x0900<=ord(ch)<=0x097F for ch in q)
    if dev and dev>=max(counts.values()):
        def score(lang):
            return sum(len(normalize(w)) for group in PACKS[lang]['words'].values() for w in group if contains(q,w))
        hi,mr=score('hi'),score('mr')
        return 'mr' if mr>hi else 'hi' if hi>mr else preferred if preferred in ('hi','mr') else 'hi'
    if max(counts.values()): return max(counts,key=counts.get)
    return preferred

def answer(c, question, language='en', bilingual=False, resident_scope=None):
    # Imported here to avoid circular dependency when the server starts.
    import app as a
    q=normalize(question)
    lang=detect(q,language)
    # Recognize English terms in mixed-language queries. For Devanagari, allow both packs.
    input_langs=list(dict.fromkeys([lang,'en']+(['hi','mr'] if lang in ('hi','mr') else [])))
    def hit(intent):
        return any(contains(q,w) for l in input_langs for w in PACKS[l]['words'][intent])
    def build(l):
        p=PACKS[l]['msg']
        def fmt(key,**kw): return p[key].format(**kw)
        if kind=='clinical': return p['clinical']
        if kind=='help': return p['help']
        if kind=='stock': return '\n'.join(fmt('stock',**x) for x in data) or p['nostock']
        if kind=='expiry': return p['expiry_header']+'\n'+'\n'.join(f"{x['medicine']} · {x['batch']} · {x['expiry']}" for x in data) if data else p['noexpiry']
        if kind=='summary':
            return '\n'.join(fmt('summary',name=x['name'],given=x['counts']['Given'],total=x['total'],missed=x['counts']['Missed'],refused=x['counts']['Refused'],overdue=x['counts']['Pending']) if x['total'] else fmt('nodata',name=x['name']) for x in data) or p['help']
        if kind=='risk':
            return '\n'.join(fmt('risk',name=x['name'],level=p[x['level']],score=x['score']) if x['score'] is not None else fmt('nodata',name=x['name']) for x in data) or NO_HIGH[l]
        return '\n'.join(f"{d['at']} · {d['resident']} · {d['medicine']} {d['strength']} · {p.get('Overdue' if a.overdue(d) else d['status'],d['status'])}" for d in data) or p['nodoses']
    data=[]
    # No medical recommendations: only read-only record queries, even if an unsupported clinical phrase is missed.
    if hit('clinical'): kind='clinical'
    elif hit('stock') and resident_scope in (None,0):
        kind='stock'; data=[x for x in a.forecasts(c) if x['days'] is not None and x['days']<=7]
    elif hit('expiry') and resident_scope is None:
        kind='expiry'; data=a.rows(c,'SELECT * FROM stock WHERE expiry<=? AND quantity>0 ORDER BY expiry',((a.ind.local_date()+timedelta(days=30)).isoformat(),))
    else:
        residents=a.rows(c,'SELECT id,name,room FROM residents')
        def name_match(r):
            name=normalize(r['name']); room=normalize(r['room'] or '')
            return bool((name and contains(q,name)) or (room and contains(q,room)))
        matches=[r for r in residents if name_match(r)]
        if not matches:
            matches=[r for r in residents if r['name'].split() and len(normalize(r['name'].split()[0]))>3 and contains(q,r['name'].split()[0])]
        # Ambiguous names are never silently resolved to one person.
        ids={r['id'] for r in matches} if resident_scope is None else {resident_scope}
        if resident_scope==0: return {'answer':PACKS[lang]['msg']['help'],'language':lang,'intent':'help'}
        if hit('risk') or hit('summary'):
            kind='summary' if hit('summary') else 'risk'
            data=[x for x in a.summaries(c) if not ids or x['id'] in ids]
            if kind=='risk' and any(contains(q,HIGH[l]) for l in input_langs): data=[x for x in data if x['level']=='High']
        elif (resident_scope is None and ids) or any(hit(i) for i in ('schedule','missed','overdue','pending')):
            kind='schedule'; data=[d for d in a.dose_rows(c,'d.day=?',(a.today(),)) if not ids or d['resident_id'] in ids]
            if hit('missed'): data=[d for d in data if d['status']=='Missed' or a.overdue(d)]
            elif hit('overdue'): data=[d for d in data if a.overdue(d)]
            elif hit('pending'): data=[d for d in data if d['status']=='Pending']
        else: kind='help'
    result=build(lang)
    if bilingual and lang!='en':
        english=build('en')
        if english!=result: result+='\n\nEnglish:\n'+english
    return {'answer':result,'language':lang,'intent':kind}
