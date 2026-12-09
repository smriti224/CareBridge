# CareBridge 9.1 — real-label scanner correction

## Apply to an existing 9.0 installation

1. Stop the server (Ctrl+C in its terminal). Back up your project and database first.
2. Extract the scanner patch ZIP. Copy its `app.py`, `label_scan.py`, `drug_catalog.py`, and `static` folder into the existing CareBridge_9_India folder (the one containing `start.bat`). Choose Replace files and merge folders. Do not replace the `data` folder. The patch contains no database or clinical records.
3. Start with `start.bat` or `start_phone_demo.bat` as before. Reload the website on your phone. No additional dependencies or paid services are needed.
4. Go to Scan to stock, enable Enhance contrast and sharpness, and choose both views of the same medicine package. Tap Extract image. On difficult labels, local OCR may take up to roughly a minute. Select the suggested generic ingredient only if it matches the physical packaging. Verify strength, expiry, batch and quantity before saving.

## Changes

- Parse actual TSV word rows without CSV quote interpretation; confidence values cannot leak into label text.
- Read overlapping foil-text regions, preserve raw grayscale edges, use smoothing and local thresholding, isolate blue/purple printing, and retry rotations independently of partial recognition.
- Parse month-name expiry stamps and prioritize strengths near product/ingredient text; suppress low-confidence isolated batch suggestions and clear competing values.
- Suggest similar generic names explicitly rather than automatically claiming a brand match. Brand catalogue matches require independent verification.
- Preserve eligible original images; use lossless PNG when it fits the upload limit and higher-quality JPEG when necessary.

## Test results

57 backend unit/integration tests passed, including the original 54 and three new regression tests. Python compilation and JS syntax checks passed. Both supplied real medicine photos were processed together with Tesseract; the original images and JPEG quality-92 copies produced a paracetamol spelling suggestion, 650 mg and expiry 2028-03-31. Batch and confirmed medicine identity remained blank. Times: around 20 seconds in this environment. The actual Haimol brand was not independently identified through a verified product database. The provided images are not included in this patch.

Physical phone/browser camera retesting remains necessary. The scanner is not a clinically validated medicine identification system. Never use OCR or a generic catalogue match as proof of a medicine's identity, batch or suitability for a patient.
