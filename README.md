# CareBridge 9.7.2 — Caregiver read-only clinical access

See [CAREGIVER_READONLY_UPDATE.md](CAREGIVER_READONLY_UPDATE.md). Caregivers can view prescription instructions, download existing clinical documents and opt into resident-specific PDF retrieval in the demo assistant; clinical writes remain restricted. No new pages or mandatory dependencies.

# CareBridge 9.7 — Compact workspace and reliability update

Start here: [COMPACT_UPGRADE.md](COMPACT_UPGRADE.md). The cumulative update preserves the multilingual and optional Ollama assistant from 9.6, keeps everyday navigation compact, adds bounded optional PDF retrieval, conservative numeric response checks, catalogue synonym matching, expiry-aware restock planning and improved in-browser notification handling. No new mandatory dependencies. Use fictional demonstration data only.

# CareBridge 9.3 — Compact scanner review

After OCR, the app automatically navigates to Verify & save. Raw OCR transcripts and manual text entry are collapsed by default; the transcripts remain available below the form. Conflicts stay visible, quality notes are summarized with a direct link to details, and verification is unchanged. No new Python packages or database migration. For an existing 9.2 installation, replace only `static/app.js`, `static/camera.js` and `static/style.css` after stopping the server. Preserve your `.venv` and `data` folders. Fresh advanced-scanner installs should use 64-bit Python 3.10–3.12.

# CareBridge 9.0 — India Family & Daily Care Edition

**Quick start (Windows, fictional demo):** extract the archive, double-click `setup.bat` to create a virtual environment and install dependencies, then `start.bat`. Open http://127.0.0.1:8000. Use admin / Demo@123. Install Tesseract if diagnostics report it missing. For a trusted private Wi-Fi demo only, `start_phone_demo.bat` creates a separate fictional database, shows possible connection URLs and creates connection QR images. Never expose HTTP or demo credentials to the internet. All three scripts require Python 3.10+ already installed. See [PERFORMANCE_GUIDE.md](PERFORMANCE_GUIDE.md) for upgrade, design, benchmarks and remaining limitations.

**9.0 features:** resident-scoped family portal, PDF/XLSX report downloads, printable Unicode report fallback, due-now dashboard, notification centre, dark/bilingual/simplified caregiver modes, advanced OCR and fuzzy medicine candidates, local barcode lookup. See [FAMILY_AND_ALERTS_GUIDE.md](FAMILY_AND_ALERTS_GUIDE.md).

The previous features remain below; 8.0 adds search indexing, SQL summaries, static compression, bounded OCR orientation fallback and confidence, navigation, responsive design and setup diagnostics. No new paid dependencies. This remains a supervised prototype, not a clinically validated system.

# CareBridge 7.0 — India Edition (smart medicine scanner)

**New:** Phone camera capture and live camera mode, automatic crop suggestions, manual crop/rotation, browser image compression, local contrast/sharpness enhancement, quality warnings, up to three photos of a single package, disagreement detection and regional OCR models. Install dependencies before launching. See [CAMERA_GUIDE.md](CAMERA_GUIDE.md). No paid API required.

# CareBridge 6.0 — India Edition (automatic drug catalogue)

**New:** Automatic RxNorm download on first server start, weekly refresh, failed-download retry, administrator website controls, persistent job status, normalized Indian catalogue uploads and offline search. See [DRUG_DATA.md](DRUG_DATA.md). No separate sync command is required for ordinary use.

# CareBridge 5.0 — India Edition

**New:** [India setup, localization and facility configuration](INDIA_GUIDE.md). Eight Indian-language draft interface packs plus English, IST scheduling, India settings and resident communication preferences. All earlier features are retained. Read the migration warning in the India guide before using older pilot data.

# CareBridge 4.0 — Community Edition

**New in 4.0:** seven facility-care pages, independently acknowledged shift handovers, medication reconciliation, resident observations and trends, care notes, appointments, emergency contacts, QR cards, physical counts and stock ledger, encrypted clinical documents, printable eMAR, accessibility controls, installable mobile web app shell, safe downtime page and hash-linked audit integrity check. All existing features are retained. See [COMMUNITY_GUIDE.md](COMMUNITY_GUIDE.md) for detailed setup, migration, and limits. No paid subscriptions are required for the implemented software.

## Inherited drug catalogue features (3.0)

**New in 3.0:** persistent searchable drug catalogue, optional public RxNorm sync, normalized licensed CDCI import, drug label lookup, OCR candidates, confirmed reference links, and ingredient-aware screening. See [DRUG_DATA.md](DRUG_DATA.md) for installation and source limitations. All 2.0 pilot features remain. The starter catalogue and published sample work offline; the server automatically attempts to retrieve the public RxNorm catalogue. Indian data still requires a licensed source file.

## Medication management for senior care

A full-stack community project implementing the RNSIT synopsis and the six intelligent features, with operational safeguards for a **supervised, synthetic-data pilot**. This release is not clinically validated, not a certified medical device, and not approved to manage real residents independently. Do not enter real patient data until the facility's clinical, privacy and security owners approve the deployment and evaluation plan.

## Quick start (Windows / PowerShell)

1. Extract this ZIP. Open the `CareBridge_9_India` folder in VS Code or Windows Terminal.
2. Install Python 3.10+ from https://www.python.org/downloads/ if needed. Select Add Python to PATH.
3. Run `py -m pip install -r requirements.txt`, then `py app.py` (or `python app.py`), or double-click `start.bat` after installing dependencies.
4. Open http://127.0.0.1:8000. The default demo mode creates a fictional dataset with 6 residents, 7 batches and 14 days of medication history. Python dependencies (including Pillow) must be installed; no npm installation is needed. The new care pages include fictional example measurements, notes and appointments.

| Demo user | Password |
|---|---|
| admin | Demo@123 |
| doctor | Demo@123 |
| caregiver | Demo@123 |
| family | Demo@123 (fresh demo database only) |

Change port with `$env:CAREBRIDGE_PORT = '8001'` before launching. Keep the terminal running. Ctrl+C stops the server. All data persists under `data/`.

## Separate pilot workspace (synthetic data only until facility approval)

Stop the demo server. Open a new PowerShell window in the folder:

```powershell
$env:CAREBRIDGE_MODE = 'pilot'
$env:CAREBRIDGE_ADMIN_PASSWORD = Read-Host 'Enter unique temporary admin password (14+ characters)'
py app.py
```

Pilot uses `data/pilot.db`, separate from `data/carebridge.db`. It rejects attempts to reuse a demo database. Open the same browser address and log in as `admin` with the password just set. Change it immediately when prompted. The temporary bootstrap password is used only on first initialization; clear the environment variable after the server has been started and account provisioned. Use different strong passwords for each staff member. Do not reuse the example or test passwords. Never enter real resident information in the demo workspace.

### Pilot walkthrough

1. Settings → Add staff: create two distinct doctor accounts and a caregiver account. Each user must change their temporary password at first sign-in. The admin can disable accounts or reset temporary passwords, ending active sessions.
2. Residents → Add resident: enter a **fictional** resident. Explicitly record allergy status (`Recorded`, `None known`, `Unknown`). Unknown is not equivalent to no allergy. A known allergy status is required before pilot prescription activation. Profile displays the stable identifier `CB-<resident id>`. For physical verification, a supervised facility must independently attach the correct identifier to the resident's wristband or ID card; do not use the screen itself as identity evidence.
3. Doctor 1 → Prescriptions → New prescription: record a synthetic scheduled whole oral tablet/capsule order with instructions, strength, units, dosage form and times. The existing safety checker runs. Known allergy or duplicate ingredient matches are blocked. Interaction warnings require acknowledgment. Attest to reference review. The order enters **Pending review**, with no dose schedule yet.
4. Doctor 2 → Prescriptions → Review: independently check the order and relevant clinical reference, enter review findings, approve or reject. The submitting account cannot approve it. Approved orders generate doses; elapsed same-day times are cancelled rather than backfilled as active orders. Reviewers must ensure the plan is appropriate; app is not a dosing engine.
5. Caregiver → Inventory → Receive stock: verify label, form, strength, batch, expiry and quantity. Optionally record the package barcode using a keyboard-wedge USB/Bluetooth barcode scanner or manually. A printed barcode is only a product identifier, not proof of batch or correct medication. Camera/photo decoding is available only in browsers that support BarcodeDetector; manual entry and keyboard scanners remain supported. Actual camera devices have not been tested. Optional drug catalogue lookup is available. OCR remains available under Scan to stock.
6. Caregiver → Medication rounds: after the scheduled time, select an actual unexpired batch and enter the physical resident ID, batch number and matching barcode if recorded. Confirm independently checked package and resident. `Given` atomically deducts that exact batch. Wrong ID, wrong batch/barcode, insufficient stock, wrong form, expired/quarantined stock, discontinued/unapproved prescription and known allergy matches prevent recording as Given. Never use a failed software entry as instruction to give or withhold medication; follow approved clinical procedures. Historical Given entry, early administration, PRN, liquids, injections, split tablets, titration and complex variable regimens are not supported in pilot.
7. Alerts & risk → Acknowledge: add an action/owner note. Alerts persist across restarts and acknowledgement does not resolve underlying issues. Unacknowledged alerts escalate in the workspace after 30 minutes (fixed demonstration threshold, not a clinical standard). Given resolves an overdue alert; replenishment resolves stock alerts; quarantining resolves expiry-stock exposure. Documented missed/refused outcomes remain as follow-up records, even after acknowledgement. Browser notifications require permission and an open, refreshing page; no guarantee of delivery.
8. Incidents → Report incident: document discrepancies/near misses, actions and who was informed. Doctor/admin can resolve with a documented note. Contact clinical staff directly for urgent events; the incident register is not an emergency response service.
9. Inventory → Quarantine: exclude a recalled, damaged or discrepant batch from availability and forecasting. The Stock reconciliation page supports a verified physical count and records quantity changes. No unquarantine or dedicated return/disposal workflow is provided; retain physical stock and follow local reconciliation procedures.
10. Safety checker → Add verified rule (doctor only): add a local interaction or medication/allergy-term rule with HTTPS reference, warning and professional attestation. This is a clinician-maintained supplementary rule list, not a comprehensive or automatically validated interaction database. Exact name matching does not resolve all brands, ingredient combinations, dose-dependent risks, allergy classes or clinical conditions. No negative checker result provides safety clearance. No automatic medicine suggestions. Care assistant is operational only.

## Original six intelligent features

| Feature | Implementation |
|---|---|
| Scan-to-stock | Actual local Tesseract OCR plus text parsing. Staff verify extracted fields. |
| Smart restock | Scheduled demand, unexpired/non-quarantined stock, earliest expiry simulation. Pilot distinguishes tablet vs capsule. Conservative forecast assumes full daily demand from today. |
| Interaction/allergy checker | Four starter pairs, exact ingredient/allergy matches and clinician-maintained local rules. Non-exhaustive. |
| Care assistant | Local intent matching and live database queries; not a cloud LLM or medical adviser. |
| Weekly smart summaries | Deterministic counts and narratives for given, missed, refused, overdue. |
| Missed-dose risk | Transparent 7-day documented gap-rate heuristic, not a validated prediction. |

Gap rate = (missed + refused + overdue unrecorded) / eligible elapsed or recorded doses × 100. Low <10%, Watch 10–24%, High >=25%, no data = No data. Overdue documentation is not proof of missed medication.

## Optional OCR

Install Tesseract using https://tesseract-ocr.github.io/tessdoc/Installation.html (Windows package may be available as `winget install UB-Mannheim.TesseractOCR`). Verify `tesseract --version`. If needed:

```powershell
$env:TESSERACT_CMD = 'C:\Program Files\Tesseract-OCR\tesseract.exe'
py app.py
```

Use Scan to stock → Try sample label → Extract image or Extract text. No images are sent to third parties. Unknown medicine names may need manual entry. Month/year expiry interpretation requires confirmation against the packaging. Staff must verify all fields before receipt.

## Optional email delivery and escalation

Set SMTP submission credentials in the environment before starting pilot. Use a facility-controlled provider, not a personal account. Example variable names (replace placeholders with actual details):

```powershell
$env:CAREBRIDGE_SMTP_HOST = 'smtp.example.org'
$env:CAREBRIDGE_SMTP_PORT = '587'
$env:CAREBRIDGE_SMTP_USER = 'dedicated-service-account'
$env:CAREBRIDGE_SMTP_PASSWORD = Read-Host 'SMTP secret'
$env:CAREBRIDGE_SMTP_FROM = 'alerts@example.org'
$env:CAREBRIDGE_ALERT_TO = 'care-team@example.org'
$env:CAREBRIDGE_ESCALATE_TO = 'supervisor@example.org'
py app.py
```

A server worker checks alerts every minute even if no browser is open. Initial notifications and escalation emails use STARTTLS; only generic alert messages are sent (no resident names, medication names or other health data). Failed deliveries retry after five minutes and show failure in the action queue. SMTP acceptance does not guarantee receipt. Email is opt-in and only sends in pilot mode. Escalation mail requires a separate configured recipient; 30-minute timing is fixed and must be reviewed by the facility. If the server is down, the worker cannot send. Acknowledgement stops escalation but does not resolve the underlying alert. SMS and push notifications with a closed browser are not implemented. Live SMTP has not been tested in this environment.

## Encrypted backups and restore

The core app is dependency-free. Encrypted backup and restore require `cryptography`:

```powershell
py -m pip install -r requirements.txt
py -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
$env:CAREBRIDGE_BACKUP_KEY = Read-Host 'Enter generated key (store securely outside database)'
# Optional: choose a protected backup directory on a separate volume
$env:CAREBRIDGE_BACKUP_DIR = 'D:\CareBridgeBackups'
py app.py
```

Settings → Create encrypted backup performs a consistent SQLite snapshot, integrity check and authenticated encryption. The worker also creates a backup on startup and once per calendar day while running when a key is configured. Keep the key in a secure separate location, with restricted access and offline copies. Do not share the key, .env or backups. The live SQLite file itself is not encrypted by this app; use an encrypted disk/volume, restricted filesystem permissions and approved retention policy. The snapshot is temporarily plaintext in the OS temporary directory during backup; use an encrypted OS volume. Automatic backups are not automatically pruned. Monitor backup jobs and test recovery regularly. Restore into a NEW path with the original key:

```powershell
py restore_backup.py 'D:\CareBridgeBackups\carebridge-example.db.enc' 'data\recovered.db'
# Only after verifying the recovered database, stop the server and set:
$env:CAREBRIDGE_DB = 'data\recovered.db'
py app.py
```

Use the same CAREBRIDGE_MODE as the backed-up database. Restore never overwrites existing files. Restore requires an approved recovery process; do not change the active patient database while staff are working.

## HTTPS deployment scaffold (not production-certified)

Included Dockerfile, compose.yaml, Caddyfile and `.env.example`. Requires Docker Compose, a dedicated domain pointing to the server, reachable ports 80/443, and a protected server. Default container runs as non-root, uses a single process/SQLite volume, Tesseract installed, timezone Asia/Kolkata, pilot mode, and Secure session cookies. The backend port is internal to the Compose network; Caddy handles HTTPS. Copy `.env.example` to `.env`, set an actual domain and strong unique initial password, optionally backup/SMTP configuration. Set file permissions so only the deployment owner can read `.env`. Run `docker compose up -d --build`; use `docker compose logs -f` to inspect startup. Open the HTTPS domain. Remove bootstrap password from `.env` after initialization, preserving other required values. Do not expose the Python HTTP server directly to the internet. Restrict access (VPN/allowlist), install updates, monitor health, ensure encrypted disk, offsite backups, and conduct penetration and capacity tests. Docker/HTTPS scaffold was not launched in this environment; validate on target server before use. A basic `/health` endpoint supports external server monitoring. For a larger multi-site deployment, migrate to a production web framework and database and add infrastructure monitoring, access segmentation and MFA. This app uses a standard-library HTTP server and single-process SQLite with local locks, not an audited production server.

## Security and architecture

HTML/CSS/JS → JSON API → Python → SQLite. Role authorization is server-side. Passwords use salted PBKDF2-HMAC-SHA256. CSRF protection, same-site HttpOnly cookies, optional Secure flag, login throttling (five failed attempts per source IP/username per 15 minutes), 30-minute pilot session duration, password-change gate and session revocation. Role access: admin creates profiles/accounts and handles stock; doctors create/review prescriptions and local rules; caregivers log rounds and stock. Admin/doctor can export logs; caregiver cannot export administration CSV or read audit trail. Audit records include usernames; audit table is not tamper-proof against server/database administrators. Family portal access is individually granted to specific residents with read-only reports; no MFA, SSO, general assigned-resident staff segmentation, immutable external audit log, or clinical interoperability in this release. Clinical health data is sensitive; local privacy/security/legal review is mandatory. Facility operations use Asia/Kolkata (IST); ensure synchronized system time.

## Test and acceptance checklist

Run `py -m unittest discover -s tests -v` with no live database. Tests create disposable synthetic databases. Tesseract test skips when not installed; backup test skips when cryptography unavailable. See TEST_RESULTS.md. Before any real-world use, complete the supervised acceptance checklist in `PILOT_ACCEPTANCE.md`. Keep existing paper/eMAR process as source of truth during synthetic evaluation.

## Files

- app.py, operations.py — APIs, SQLite schema/migrations, safeguards, alert worker, encrypted backup.
- static/ — responsive UI and fictional sample image.
- restore_backup.py — offline authenticated backup recovery.
- tests/ — original and pilot HTTP tests.
- Dockerfile, compose.yaml, Caddyfile, .env.example — deployment scaffold.
- screenshots/ — updated demo browser captures.
- PILOT_ACCEPTANCE.md — operational/clinical acceptance checklist.

Starter safety rule source references are preserved from the original project (DailyMed labels for warfarin, lisinopril, sildenafil); these references and rules must be independently checked for currency and applicability before use. Local rule authors are responsible for reference verification. No licensed comprehensive drug knowledge base is included.

## CareBridge 9.2 scanner update

See [ADVANCED_SCANNER.md](ADVANCED_SCANNER.md) and run `setup_advanced_scanner.bat` for optional local OpenCV, neural PP-OCR and ZXing packages. Existing installations can use the database-free patch.

## 9.4 caregiver preferences
See [Resident preferences guide](RESIDENT_PREFERENCES.md) for the new editor and update steps.
