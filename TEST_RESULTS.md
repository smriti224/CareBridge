# CareBridge 9.7 checks (11 Dec 2026)

- Full automated backend suite: 82 tests passed (includes 5 new checks for synonym search/OCR, expiry-aware restock, unsupported numeric output fallback, mixed-language clinical filtering, real text PDF retrieval with resident/role scope and integrity checks). No failures.
- Existing mobile AI browser test passed with a simulated Ollama endpoint. New desktop/mobile compact navigation smoke test passed, including access to hidden tools, PDF opt-in, scope reset, no overflow and no JavaScript errors. JavaScript syntax checks passed.
- No real Gemma inference, Windows installer, physical phone, native notification or clinical validation performed. PDF parsing tested locally with pypdf; the optional setup script was not run on Windows.

# CareBridge 7.0 scanner regression results

43 automated tests passed (35 inherited + 8 new). Actual English OCR on two complementary and conflicting synthetic labels, Hindi OCR on synthetic Devanagari label, Unicode field parsing, quality warnings, malformed data, missing-language and busy rejection, and authenticated role permissions. Chromium harness used an actual local backend via a fetch bridge; sample upload, real OCR, multiple image selection, crop/rotation controls, reset of stale scan results and a 390px mobile viewport passed without JS errors. Physical phone capture, live permission, actual commercial labels, all non-Hindi regional OCR and Docker/Windows installation have not been validated. See CAMERA_GUIDE.md.

# CareBridge 6.0 — Automatic catalogue verification

- 35/35 backend tests passed: 30 inherited tests plus 5 new integration tests for role restrictions, duplicate job rejection, successful mocked download, failed-download preservation, automatic scheduling, restart recovery, CSV/TSV validation, licence confirmation, atomic replacement and non-recycled reference IDs.
- Chromium fetch-bridge harness against the actual local HTTP backend: admin download queue, indeterminate progress, auto-update preference, successful search refresh, CSV upload, simulated provider failure and retry availability. No uncaught JavaScript errors. `CHROMIUM_PATH=/usr/bin/chromium python tests/browser_drug_jobs.py` (Playwright needed only for browser tests).
- Actual `python app.py` startup against a fresh temporary database automatically queued RxNorm under the System actor. The live attempt failed due to network restrictions and all 42 bundled example records remained available.
- All external reference responses in the automated tests were synthetic fixtures. Live NLM access was attempted but DNS resolution failed in the sandbox. No full RxNorm/CDCI dataset or synthetic test dataset is bundled. Test on the host computer before relying on imported data. The screenshot of the new panel shows a fresh demo database.
- Existing pilot safety restrictions remain. New controls have partial draft interface translations; licence, safety and error text remains English. Real deployment, clinical validation, professional review and legal compliance remain outside the test scope.

## Previous release results

# CareBridge 5.0 — India Edition test results

- 30 backend integration/unit tests passed (26 retained plus 4 India-specific tests). Run `py -m unittest discover -s tests -v`.
- Verified IST clock independent of host time zone, 36 state/UT options, profile validation, administrator-only editing, Unicode communication preferences and legacy pilot time-zone migration guard.
- Chromium test harness connected to the actual backend: switched all eight Indian-language packs, verified translated login and rounds navigation, unchanged English dose status payload values and medicine names, successful localized Missed submission, facility settings and resident communication forms, and mobile view. No uncaught JS errors in this test. Browser harness uses a Python fetch bridge because direct sandbox localhost navigation was restricted.
- Screenshots are from fictional demo records. Translation coverage is partial (163 keys per pack); native-speaking clinical review, real-device testing, Windows, live external drug APIs, SMTP, Docker and facility deployment remain unverified.

## Prior CareBridge 4.0 results

# CareBridge 4.0 verification

Test environment: Linux sandbox, Python 3.13, SQLite, Tesseract, cryptography, qrcode, Node and Chromium. All records and attachments used in tests and screenshots are fictional.

## Automated results

`python -m unittest discover -s tests -v`: **26 tests passed** (19 inherited tests, 7 new community tests).

- Existing 19: demo and pilot bootstrapping, medication records, forecasts, image OCR, dose/duplicate prevention, CSRF, roles, independent review, ID/batch/barcode rejection, competing submissions, incidents and alerts, session revocation, encrypted backup/restore, drug catalogue search, reference confirmation, ingredient matches, import/sync parsers and mocked external drug-provider responses.
- New 7: independent handover acknowledgement and role checks; observation format/range checks, care notes and visit status; doctor reconciliation without medication changes; physical stock count access and stale-count rejection, stock receipt and dose ledger; emergency contact permissions and actual PNG QR generation; encrypted attachment upload/download, denial of caregiver access and unsupported filename; audit-chain mutation detection, role check, health and manifest routes.
- `node --check static/app.js` and `node --check static/community.js`: passed.
- Chromium harness: rendered all 21 pages, submitted the new handover, observation, notes, appointment, reconciliation, count, emergency contact and encrypted-document forms; fetched QR PNG from the real backend; checked medication record filters, trend chart, audit display, accessibility toggle and mobile viewport/navigation. No uncaught JS errors. Direct browser navigation is blocked by the sandbox; the harness injects the actual frontend and bridges fetch requests to the actual local HTTP server. It does not constitute end-to-end HTTPS/PWA or physical-camera validation. Older screenshots inherited from 3.0 are illustrative of the retained pages; newer screenshots show 4.0.

## Not verified

Full external drug downloads and live API requests, Windows, actual mobile installation and service-worker outage behavior, physical scanner/camera hardware, production Docker/TLS, real SMTP, printer output, large-scale performance, independent security testing, real patient data or clinical validation. No real patient data, generated keys or live databases are bundled. See COMMUNITY_GUIDE and PILOT_ACCEPTANCE.

## 8.0 — Performance and design
- 47/47 backend integration tests passed (43 existing + 4 new: SQL summary equivalence/WAL, search index synchronization and fallback, static gzip and authenticated history pagination, OCR confidence).
- Chromium bridge: all 22 routes, Ctrl+K search including resident profile, OCR score, mobile quick navigation; no uncaught JS errors. Existing camera and India browser harnesses passed.
- Benchmarks on synthetic 40,042 catalogue records and 54,035 administration rows: selective search 14.67 ms → 0.40 ms; rolling seven-day summary 402.93 ms → 0.09 ms (median 8 warm calls). See PERFORMANCE_GUIDE.md for scope and limitations. Not clinical validation or an end-to-end load test.
- Windows scripts, physical phones, live APIs and production deployment remain untested.

## 9.0 — Family and daily care
- **54/54 automated backend integration tests passed** (47 inherited, 7 new). New tests include family-only API scoping and mutation denial; actual PDF and Excel content verification for resident and all-resident scopes; consent grant/revoke against an active family session; exact 08:00 IST due alert, acknowledgement independence and disappearance after recording; fuzzy medicine suggestions and recorded barcode lookup; literal spreadsheet cell text; Unicode printable report escaping and access isolation.
- Chromium fetch-bridge harness (`tests/browser_family.py`) passed staff PDF and Excel browser downloads, notification centre, family access dialog, family-only portal and report download, dark mode, bilingual Hindi/English navigation, toggleable simplified caregiver workspace, and 390px mobile viewport. No uncaught JavaScript errors. Direct browser navigation remained blocked by the sandbox, so network access was bridged to the actual HTTP backend; local storage was emulated in the harness. Actual deployment, browser permission flows, native camera hardware and phone installation remain untested.
- Sample PDF rendered and visually inspected; workbook verified with openpyxl and PDF content checked using pypdf. Direct PDF only supports Latin-script records; browser-printable Unicode fallback and XLSX preserve native-script data.
- New adaptive OCR fallback was added and existing OCR regressions passed, but no representative physical medicine package dataset or calibrated recognition benchmark was used. External data availability, database migration on real facility data, and clinical/security validation remain unverified. No test databases or patient records are bundled.

## 9.2 advanced scanner verification

- 63/63 backend tests passed (including six new vision tests).
- OpenCV actual preprocessing and perspective transform on synthetic label; QR decode on generated QR payload.
- Two supplied real Haimol photos: possible HAIMOL 650 printed text (also partial IMOL 650), possible paracetamol ingredient, strength 650 mg, expiry March 2028; batch blank; no code decoded. OpenCV + Tesseract used, ~30 seconds.
- Neural OCR adapter conflict and fallback tests used simulated responses; RapidOCR and ZXing not installed because package installation was unavailable. Live inference, ZXing decoding, Windows launcher and physical phone not verified.
- JavaScript syntax checks passed.


## 9.3 compact scanner review
Passed `tests/browser_scan_review.py` in Chromium (390×844), using the real local backend and two fictional sample label photos with classic Tesseract OCR, plus a deliberately long simulated two-photo OCR result with conflicting batch and quality notes. Verified automatic focus and scroll, closed raw text, bounded transcript scrolling, visible conflict warnings, photo-edit invalidation, manual text extraction and no uncaught JavaScript errors. Node syntax checks passed for camera.js and app.js. Existing backend and dependencies unchanged; full backend suite not rerun for this UI-only update. Physical phone testing still needed.

## 9.4 regression
67 tests passed (unittest discover -s tests, 31.833 seconds). New HTTP tests cover caregiver editing and audit attribution, protected fields and family isolation, stale revisions, and non-destructive migration. Chromium mobile harness passed in simplified caregiver mode. Physical phone testing remains pending.
