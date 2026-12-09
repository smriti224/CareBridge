# CareBridge 8.0 — Performance & Design Edition

## Start here
- Windows with Python 3.10+: run `setup.bat` once (creates `.venv` and installs requirements); run `start.bat`; open http://127.0.0.1:8000. Demo sign-in admin / Demo@123. Or install requirements and run `py app.py` as in previous releases.
- Install Tesseract separately if needed: `winget install UB-Mannheim.TesseractOCR`. For regional OCR files follow CAMERA_GUIDE.md. `py doctor.py` reports Python, dependencies, SQLite search support and OCR languages; no personal records accessed.
- `start_phone_demo.bat` uses an isolated `data/phone_demo.db`, binds to all network interfaces and displays candidate IPv4 URLs/connection QR files. Use fictional records and a trusted private Wi-Fi network only. No firewall bypass or internet exposure. Native photo capture depends on browser; live camera requires HTTPS.
- Existing data: stop the previous server, make and verify a backup (including the document key and encrypted backups), then restore/copy the closed database to the appropriate new data location or explicitly configure CAREBRIDGE_DB. SQLite WAL introduces `-wal` and `-shm` sidecars: never copy an active database file alone. Keep one running instance per database; migration happens on startup. Do not replace a facility's existing database with demo data.

## Implemented
- SQLite WAL mode, indexes for dose dates/status, prescription residents, stock expiry and catalogue source. Optional FTS5 trigram index accelerates ASCII alphanumeric substring terms >=3 characters; original literal LIKE filters remain for correctness. Insert/update/delete triggers maintain the index, including catalogue synchronization. Standard LIKE search remains available on SQLite builds lacking trigram support.
- Seven-day summaries aggregate only relevant dates in SQL; stock forecast groups are built once rather than repeatedly scanning all medicines and querying mode. Assistant daily schedule uses a targeted query. Authenticated `/api/dose-history?from=YYYY-MM-DD&to=YYYY-MM-DD&offset=0&limit=100` supports date filtering and pagination (maximum 200 records per request). The existing frontend still requests the full state; eMAR and CSV are not truncated.
- Compact JSON serialization, gzip for public static HTML/JS/CSS only, no-store for clinical data. Background polling avoids hidden tabs and active forms, compares responses before redrawing, and ignores outdated refresh responses. Connection failures show a warning not to repeat an uncertain medication entry. No clinical data caching or offline writes.
- Refined desktop and phone dashboard, quick actions, page/resident/room search (Ctrl+K), bottom mobile navigation, improved cards, sticky header, larger controls and active navigation indicators. Uses local fonts and retains original accessibility mode and language packs. New UI labels have English fallback.
- OCR now parses Tesseract TSV word confidence and uses bounded alternate rotation attempts when the first pass finds no recognizable fields. Text score is an average OCR word confidence, NOT a calibrated drug identity, dosage accuracy or clinical safety score. All existing package confirmation and cross-photo conflict handling remains.

## Benchmark (synthetic data, one local environment)
40,042 catalogue records including 40,000 fictional entries; 54,035 dose rows. Median of 8 warm invocations, one selective substring search `BenchmarkNeedle` and a seven-day summary. Same synthetic fixtures in versions 7 and 8. No network, rendering, multi-user or actual drug dataset performance inferred.

| Operation | v7 | v8 |
|---|---:|---:|
| Selective catalogue query | 14.67 ms | 0.40 ms |
| Weekly-summary computation | 402.93 ms | 0.09 ms |
| v8 app.js network transfer without/with gzip | 69,592 B uncompressed | 22,457 B compressed |

Static transfer measurements are from the benchmark before final small accessibility changes. Run `python tests/benchmark.py PATH_TO_PROJECT` to measure either version (synthetic records only, temporary database). Timings will vary. The large summary speedup reflects excluding almost all historical records in this test, not a full-page speedup.

## Validation and limitations
47 automated tests passed in Linux; Chromium harness exercised 22 pages, search, scanner, mobile navigation, and 8 translated interface packs. Actual Android/iPhone cameras, Windows batch scripts, live external APIs, SMTP and production HTTPS not tested. OCR tests are synthetic, not real medicine packaging. Existing safety-rule coverage is limited; professional verification is still necessary. No fuzzy matching, perspective correction, universal barcode/GS1 lookup, complete localization, 2FA, PostgreSQL, multi-tenant architecture, or fully paginated frontend was added in this release. No clinical claims, certification or production readiness implied. New features preserve the original explicit verification and safety limits. Full Indian drug dataset still must be obtained under appropriate licence and imported. No paid API subscriptions required for implemented functionality.
