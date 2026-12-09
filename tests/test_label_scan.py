import base64,io,sys,unittest,shutil
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw,ImageFont,ImageFilter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app, label_scan as ls

def encoded(im):
    out=io.BytesIO();im.save(out,'PNG');return base64.b64encode(out.getvalue()).decode()
def fixture(lines):
    im=Image.new('RGB',(1000,520),'#eeeeee');d=ImageDraw.Draw(im)
    font=ImageFont.truetype('DejaVuSans.ttf',60)
    for i,line in enumerate(lines):d.text((55,50+i*110),line,font=font,fill='#171717')
    return im

class LabelTests(unittest.TestCase):
    def test_quality(self):
        im=Image.new('RGB',(800,500),'white');_,warnings=ls.prepare(im)
        self.assertTrue(any('blur' in w for w in warnings));self.assertTrue(any('glare' in w for w in warnings))
    def test_invalid_inputs(self):
        for data in ('not base64!',base64.b64encode(b'not an image').decode(),encoded(Image.new('RGB',(20,20)))):
            with self.assertRaises(ValueError):ls.decode(data)
        for b in ({'images':[]},{'images':['x']*4},{'images':['x'],'language':'../eng'},{'images':['x'],'enhance':'yes'}):
            with self.assertRaises(ValueError):ls.scan_images(b,'tesseract',app.extract)
    def test_unicode_fields(self):
        r=app.scan({'text':'METFORMIN ५०० mg\nबैच: ABC550\nसमाप्ति: १२/२०३०'})
        self.assertEqual((r['medicine'],r['strength'],r['batch'],r['expiry']),('Metformin','500 mg','ABC550','2030-12-31'));self.assertIn('५००',r['text'])
    def test_real_multi_image_conflict(self):
        if 'eng' not in ls.installed(app.ocr_path()):self.skipTest('English OCR not installed')
        a=encoded(fixture(['METFORMIN 500 mg','BATCH: TEST550','EXPIRY: 12/2030']))
        b=encoded(fixture(['METFORMIN 500 mg','BATCH: TEST660','EXPIRY: 12/2030']))
        r=app.scan({'images':[a,b],'language':'eng','enhance':True})
        self.assertEqual(r['medicine'],'Metformin');self.assertEqual(r['batch'],'');self.assertEqual(set(r['conflicts']['batch']),{'TEST550','TEST660'});self.assertEqual(len(r['photos']),2)
    def test_real_complementary_views(self):
        if 'eng' not in ls.installed(app.ocr_path()):self.skipTest('English OCR not installed')
        a=encoded(fixture(['METFORMIN 500 mg'])); b=encoded(fixture(['BATCH: TEST550','EXPIRY: 12/2030']))
        r=app.scan({'images':[a,b],'language':'eng','enhance':False});self.assertEqual((r['medicine'],r['batch'],r['expiry']),('Metformin','TEST550','2030-12-31'));self.assertFalse(r['conflicts'])
    def test_hindi_ocr(self):
        if not {'eng','hin'}.issubset(ls.installed(app.ocr_path())):self.skipTest('Hindi OCR not installed')
        p=Path('/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf')
        if not p.exists():self.skipTest('Hindi test font not installed')
        im=Image.new('RGB',(1050,420),'white');d=ImageDraw.Draw(im);font=ImageFont.truetype(str(p),72);d.text((40,35),'बैच: ABC550',font=font,fill='black');d.text((40,180),'समाप्ति: १२/२०३०',font=font,fill='black')
        r=app.scan({'images':[encoded(im)],'language':'hin'});self.assertTrue(any('\u0900'<=c<='\u097f' for c in r['text']));self.assertEqual(r['language'],'hin')
    def test_tsv_quotes_cannot_leak_metadata(self):
        # Literal quotes from reflective foil used to swallow the next TSV rows.
        lines=['level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext',
               '5\t1\t1\t1\t1\t1\t10\t10\t20\t20\t80.123456\t"',
               '5\t1\t1\t1\t1\t2\t30\t10\t20\t20\t5.493713\tG',
               '5\t1\t1\t1\t2\t1\t10\t30\t20\t20\t92.1\tParacetamol',
               '5\t1\t1\t1\t2\t2\t30\t30\t20\t20\t96.1\t650',
               '5\t1\t1\t1\t2\t3\t50\t30\t20\t20\t97.1\tmg']
        text,confidence=ls.parse_tsv('\n'.join(lines)); self.assertNotIn('5.493713',text);self.assertNotIn('\t',text)
        r=app.extract(text);self.assertEqual((r['medicine'],r['strength']),('Paracetamol','650 mg'))
    def test_realistic_foil_transcript(self):
        r=app.extract('Pafacetamo! Japlets\\PI650.mg\nEXP.MAR.20 28\nMFG.APR.2026')
        self.assertEqual(r['medicine'],'');self.assertEqual(r['strength'],'650 mg');self.assertEqual(r['expiry'],'2028-03-31');self.assertEqual(r['batch'],'');self.assertTrue(any(x['ingredient']=='Paracetamol' for x in r['ingredient_hints']))
    def test_ambiguous_strength_and_batch(self):
        r=app.extract('Paracetamol tablets 500 mg\nParacetamol tablets 650 mg\nB.No. ABC123\nB.No. ABC124')
        self.assertEqual(r['strength'],'');self.assertEqual(r['batch'],'');self.assertEqual(set(r['field_conflicts']['strength']),{'500 mg','650 mg'})
    def test_missing_language_and_busy(self):
        with patch.object(ls,'installed',return_value=['eng']):
            with self.assertRaisesRegex(ValueError,'not installed'):app.scan({'images':['x'],'language':'kan'})
        ls.SLOTS.acquire()
        try:
            with self.assertRaisesRegex(ValueError,'Another label scan'):ls.scan_images({'images':['x']},'tesseract',app.extract)
        finally:ls.SLOTS.release()
