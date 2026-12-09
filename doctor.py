"""Local setup diagnostic; no patient data or credentials accessed."""
import importlib.util, os, socket, sys, sqlite3
from pathlib import Path

def addresses():
    out=set()
    try:
        for x in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET):
            ip=x[4][0]
            if not ip.startswith(('127.','169.254.')): out.add(ip)
    except OSError: pass
    return sorted(out)

def main():
    print('CareBridge setup diagnostics')
    print('Python:',sys.version.split()[0], '(OK)' if sys.version_info>=(3,10) else '(requires 3.10+)')
    print('SQLite:',sqlite3.sqlite_version)
    with sqlite3.connect(':memory:') as c:
        try:c.execute("CREATE VIRTUAL TABLE f USING fts5(t,tokenize='trigram')");print('Indexed catalogue search: available')
        except sqlite3.Error:print('Indexed catalogue search: unavailable; standard search will work')
    for name in ('PIL','qrcode','cryptography','reportlab','xlsxwriter'):
        print(name+':', 'installed' if importlib.util.find_spec(name) else 'missing; run setup.bat')
    if importlib.util.find_spec('PIL'):
        import app,label_scan
        print('Tesseract:',app.ocr_path() or 'not found; on Windows run winget install UB-Mannheim.TesseractOCR')
        print('Optional scanner engines:', label_scan.av.capabilities())
        print('Installed OCR models:', ', '.join(label_scan.installed(app.ocr_path())) or 'none')
    if '--phone' in sys.argv:
        port=int(os.getenv('CAREBRIDGE_PORT','8000')); ips=addresses()
        print('\nConnect both devices to the same trusted Wi-Fi. Candidate URLs (choose your Wi-Fi adapter):')
        for ip in ips:
            url=f'http://{ip}:{port}';print(url)
            if importlib.util.find_spec('qrcode') and importlib.util.find_spec('PIL'):
                import qrcode
                path=Path(__file__).resolve().parent/f'phone-{ip}.png';qrcode.make(url).save(path);print('  Connection QR:',path)
        if not ips: print('No network address detected; run ipconfig and locate the Wi-Fi IPv4 address.')
        print('HTTP demo only; HTTPS required for secure use and full live camera access.')
if __name__=='__main__': main()
