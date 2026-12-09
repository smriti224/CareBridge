# CareBridge 7.0 — Smart medicine scanner

## Setup on the server (Windows)

1. Install Python 3.10+ and run `py -m pip install -r requirements.txt` from this folder. Pillow is required by this release.
2. Install Tesseract 5 using `winget install UB-Mannheim.TesseractOCR` if it is not already installed. Restart the terminal. Run `tesseract --version` and `tesseract --list-langs`. If Tesseract is not on PATH, use `$env:TESSERACT_CMD = 'C:\Program Files\Tesseract-OCR\tesseract.exe'` (adjust to your actual path).
3. Start with `py app.py`. For a fictional-data phone demo on a trusted private LAN: `$env:CAREBRIDGE_BIND = '0.0.0.0'` then `py app.py`; use `ipconfig` to find the Wi-Fi IPv4 address. On your phone visit `http://<IPv4>:8000`. Do not expose this demo server directly to the public internet. Use HTTPS for protected facility access.
4. Login as demo admin or caregiver (`Demo@123`); open **Scan to stock**.

## Camera workflow

- **Take photo** requests the rear camera through the phone browser's native photo picker. The browser may offer an existing image instead. **Choose photos** supports the gallery. Both work without live-camera permission where supported. **Live camera** uses getUserMedia and requires HTTPS or localhost, a compatible browser and permission. For phones on plain HTTP use the photo picker. Stop camera closes all video tracks; camera also stops on page change, refresh or sign-out. The camera never records audio.
- Add at most three photos of the **same package and batch** (e.g., name and strength, batch and expiry, another view). Do not mix multiple boxes. For photos with a plain shared background, a conservative auto-crop is proposed. The original normalized image is retained in the session: preview, manually adjust four crop margins, rotate 90 degrees, or restore the full photo. Check every printed detail before extraction. Cropping is a heuristic, not medicine-package segmentation.
- The browser resizes and JPEG-compresses photos before upload, strips original file metadata via canvas re-encoding, and limits each encoded image to ~1.7 MB. Original device photos are not changed. Browser memory limits and image formats vary; JPEG is recommended. HEIC works only if the browser can decode it. The server accepts PNG, JPEG and WebP, limits combined decoded image bytes to 6 MB and each image to 20 MP. It validates format and rejects animation. Images are kept in memory or in temporary files during OCR, not saved as inventory attachments.
- Choose English or a regional language. Regional OCR runs English plus the selected regional model. **Enhance contrast and sharpness** applies grayscale, autocontrast and unsharp masking on the server. It can make faded or mildly soft printing easier to read. Quality notes flag potentially blurred, bright/glary, dark or low-contrast images. They are heuristic indicators, not accuracy or confidence scores. No algorithm can reliably reconstruct text lost to reflections or severe blur; retake such photos at another angle. Disable enhancement if original OCR is better.
- Tap **Extract image**. The server reads each photo independently, returns original recognized text per photo, highlights inconsistent recognized values and leaves conflicting fields blank. A single recognized value from several views is still unverified; catalogue candidates are suggestions only. Review every field against the packaging. Confirm reference, enter actual quantity, dosage form as required, check the verification box, and save. No stock is created automatically. Unknown medicine names, missed fields, complex formulations and unfamiliar Indian-language field labels must be checked and entered manually. Never identify unlabelled pills by appearance.

## Free Indian-language OCR models

The website lists installed Tesseract models dynamically; missing languages are disabled. Interface languages and OCR models are separate. You need only English for English-labelled packaging. For regional OCR, install appropriate language data on the server (not the phone). Tesseract's official free model files: https://github.com/tesseract-ocr/tessdata_fast and https://tesseract-ocr.github.io/tessdoc/Data-Files.html. Download selected `.traineddata` files and place them in Tesseract's `tessdata` directory (usually `C:\Program Files\Tesseract-OCR\tessdata` on Windows, administrator permission may be needed). Use `tesseract --list-langs` to confirm. Refresh the scan page. Dockerfile requests the English and regional language packages during build; Docker build has not been tested here.

| Language | Model |
|---|---|
| English | eng |
| Hindi | hin |
| Kannada | kan |
| Tamil | tam |
| Telugu | tel |
| Marathi | mar |
| Bengali | ben |
| Malayalam | mal |
| Gujarati | guj |
| Punjabi (Gurmukhi) | pan |
| Odia | ori |
| Assamese | asm |
| Urdu | urd |

Regional field parsing recognizes selected draft aliases for batch/expiry and some units, and normalizes Unicode digits; it does not translate medicine names, clinical instructions, or every possible printed phrase. Regional-language interface controls have draft translations, with English fallback. All medical information must be verified. Only Hindi and English synthetic image OCR were exercised end-to-end in this environment; all other model options need testing with representative labels. The full RxNorm and licensed Indian CDCI datasets retain the prior setup requirements (see DRUG_DATA.md). No paid service or API key is needed for the scanner.

## Safety and test scope

One image OCR job can run at a time with bounded input sizes and timeouts; OCR runs outside the database lock so other facility operations are not held up by it. The scan requires an authenticated stock-receiving role and CSRF token; session validity is checked after OCR. No actual patient information or medicine photos were used in testing. Chromium exercised the image picker, sample OCR, multiple images, crop and rotation, and phone viewport. Real phone hardware, live camera permission, Windows installation, Docker build, actual medicine packaging accuracy and clinical deployment remain untested. The application remains a supervised prototype, not clinically validated.
