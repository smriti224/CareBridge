import sys,unittest,base64,io,shutil
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import advanced_vision as av, label_scan as ls, app

class AdvancedVisionTests(unittest.TestCase):
    def test_neural_fallback(self):
        with patch.object(av,'capabilities',return_value={'neural':False}):
            data,note=av.neural_read(Image.new('RGB',(300,300)))
            self.assertIsNone(data);self.assertIn('Tesseract',note)
    def test_neural_worker_timeout(self):
        import subprocess
        with patch.object(av,'capabilities',return_value={'neural':True}),patch.object(av.subprocess,'run',side_effect=subprocess.TimeoutExpired('worker',1)):
            result,note=av.neural_read(Image.new('RGB',(300,300)),1)
            self.assertIsNone(result);self.assertIn('fallback',note)
    def test_actual_qr_decode(self):
        if not (av.available('cv2') or av.available('zxingcpp')):self.skipTest('Optional code decoder not installed')
        import qrcode
        value='CB-TEST-12345';im=qrcode.make(value).convert('RGB')
        self.assertTrue(any(c['text']==value for c in av.codes(im)))
    def test_preprocessing(self):
        if not av.available('cv2'):self.skipTest('OpenCV not installed')
        im=Image.new('RGB',(800,800),'#222222');draw=ImageDraw.Draw(im);draw.polygon([(100,110),(710,80),(740,680),(80,730)],fill='#dddddd');draw.text((250,400),'SAMPLE 650',fill='#bb0000')
        before=im.tobytes();out=list(av.views(im));self.assertTrue(any(x[0]=='cv contrast' for x in out));self.assertTrue(any(x[0]=='cv perspective' for x in out));self.assertEqual(im.tobytes(),before)
    def test_brand_text_is_not_auto_identification(self):
        passes=[('cv red 0','HAIMOL650 ABC 200',82,{}),('primary','FAKENAME650',90,{})]
        self.assertEqual(ls.brand_text_hints(passes,'650 mg')[0]['text'],'HAIMOL 650');self.assertEqual(ls.brand_text_hints(passes,'500 mg'),[])
    def test_neural_conflicting_strength(self):
        if 'eng' not in ls.installed(app.ocr_path()):self.skipTest('English OCR not installed')
        im=Image.new('RGB',(500,500),'white');out=io.BytesIO();im.save(out,'PNG')
        # Adapter output simulated; integration tests exercise actual Tesseract separately.
        with patch.object(av,'capabilities',return_value={'neural':True,'opencv':False,'zxing':False}),patch.object(av,'neural_read',return_value=(('Paracetamol tablets 500 mg',95),'Neural OCR reading included')),patch.object(ls,'read_words',return_value=('Paracetamol tablets 650 mg',95)),patch.object(av,'codes',return_value=[]):
            r=app.scan({'images':[base64.b64encode(out.getvalue()).decode()],'enhance':False})
            self.assertEqual(r['strength'],'');self.assertEqual(set(r['conflicts']['strength']),{'500 mg','650 mg'});self.assertIn('RapidOCR',r['engines'])
