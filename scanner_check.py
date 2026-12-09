"""Verify actual optional OCR inference and QR decode, not just imports."""
import advanced_vision as av
from PIL import Image
from pathlib import Path
import qrcode
if __name__=='__main__':
    print('Installed packages:',av.capabilities())
    im=Image.open(Path(__file__).parent/'static'/'sample-label.png').convert('RGB')
    result,note=av.neural_read(im,timeout=60)
    print(note);print('Neural OCR test:',result[0] if result else 'FAILED')
    codes=av.codes(qrcode.make('CAREBRIDGE-SCANNER-TEST').convert('RGB'))
    print('QR test:',codes)
    if not result or not any(c['text']=='CAREBRIDGE-SCANNER-TEST' for c in codes):raise SystemExit(1)
