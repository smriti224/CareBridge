# CareBridge 9.2 — Advanced scanner

Install only on the computer hosting CareBridge. No cloud inference, payment or API keys. Existing Tesseract and Indian language models remain supported. This is a review aid, not a validated drug identification system.

## Installation (Windows)

1. Stop the server. Back up your entire project folder and database.
2. Extract the patch into the project root (the folder containing `app.py`), replacing files when prompted. The patch contains no database. Alternatively, use the full project in a new folder (fresh demo database unless a separately backed-up database is migrated).
3. If you are using a fresh folder, run `setup.bat` first. Ensure Tesseract is installed.
4. Double-click `setup_advanced_scanner.bat`. It installs optional packages into the same `.venv` used by the launcher and runs an actual sample neural inference and QR check. Internet is needed for installation. A 64-bit Python 3.10–3.12 environment is recommended for the pinned optional wheels. If this fails, the original Tesseract scanner remains usable. Do not delete your database to fix a package installation.
5. Restart `start.bat` or `start_phone_demo.bat`. Reload the browser. In Scan to stock, select Advanced (automatic fallback). Check installed engine indicators; check the result's engines-used line after extraction. A package indicator only means import discovery, not successful inference. The self-test and result line are the inference checks.

Manual self-test: `.venv\Scripts\python.exe scanner_check.py`.

## Engines

- Tesseract (existing): all installed regional OCR packs; primary and rotated reading strategies remain.
- OpenCV: optional bilateral noise filtering, local contrast equalization, red-ink isolation, and perspective correction for a detected large convex four-corner candidate. These are secondary views of the original image, not changes to the source photograph. Perspective correction is not applied if a plausible quadrilateral is not found.
- RapidOCR ONNX 1.4.4: optional CPU neural text detection/recognition based on PP-OCR models, used for English only in this integration. It runs in a separate bounded subprocess concurrently with classic OCR. Installation uses its packaged models. If the engine is absent, returns no text, fails, or times out, Tesseract remains available. No native PaddlePaddle installation is required. The neural inference path has not been executed in the development sandbox; mocked results and failure handling were tested, and the supplied self-test verifies the live engine on your computer.
- ZXing-C++: optional multi-format code decoding, including supported QR, Data Matrix and linear barcode symbologies. OpenCV QR decoding is the fallback. Decoded payloads are displayed as unverified text, never opened as URLs. A locally recorded exact barcode may return historical stock matches; those matches do not establish current batch or medicine identity. GS1 application identifiers are not automatically interpreted or verified, and this is not a national barcode registry.

## Using the scanner

Use the existing native photo capture on your phone (live camera requires HTTPS). Take up to three photos of the same package and batch, keep the label in focus, and preserve the original unless a crop actually improves visibility. Choose Advanced, English, and enable enhancement. Review observed brand text, generic spelling suggestions, field disagreements, and any decoded codes. Verify the physical medicine name, strength, batch, expiry and quantity before saving. Uncertain or conflicting fields can remain blank; do not guess them. The original package may contain different strengths, variants or other active ingredients. No clinical decision should rely on scanner output.

## Test on the reported Haimol package

The two supplied photographs were processed in the development environment using real OpenCV + Tesseract, with neural and ZXing packages unavailable. The result contained a possible printed brand `HAIMOL 650` (also a partial `IMOL 650` reading), a fuzzy paracetamol ingredient suggestion, 650 mg, and 2028-03-31 (printed March 2028, month-end representation). The uncertain batch was left blank. QR decoding did not succeed on those damaged images. Runtime was approximately 30 seconds in the development environment; not a performance guarantee. Photos are not included in the ZIP. The neural engine may improve recognition, but no measured accuracy claim is made until it is tested on actual packaging. The full clinical and security validation limitations of the existing project remain.

References: https://pypi.org/project/rapidocr-onnxruntime/1.4.4/ ; https://github.com/zxing-cpp/zxing-cpp/tree/master/wrappers/python ; https://docs.opencv.org/
