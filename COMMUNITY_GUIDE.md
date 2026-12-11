# CareBridge 4.0 — Community Edition guide

## Quick start (Windows PowerShell)

Extract the archive and open `CareBridge_4` in VS Code. With Python 3.10 or newer:

```powershell
py -m pip install -r requirements.txt
py app.py
```

The first command enables optional QR and encrypted document/backup features. The server now automatically attempts to download active RxNorm reference records if the official API is reachable. It is not a clinical interaction engine. The core demo runs without pip packages or network access: `py app.py`. Open http://127.0.0.1:8000 and use `admin`, `doctor` or `caregiver` with `Demo@123`. All demo data are fictional. No paid service is required. See README and DRUG_DATA for additional setup.

## Upgrade existing 3.0 data

1. Stop the 3.0 and 4.0 servers. Keep the original 3.0 folder and back up its entire `data` directory and any encryption keys. Do not move or overwrite the only copy of an operational database.
2. Copy the old `data` directory into the new `CareBridge_4` folder. Keep the same workspace mode and database path. Demo and pilot databases must never be combined. Verify that any SQLite journal/WAL is checkpointed or use the application's verified backup/recovery procedure.
3. Start 4.0 against a disposable copy first. The migration creates additional tables/columns, records current batch opening balances and links existing audit records. It does not invent prior stock transactions or establish authenticity of older audit rows. No fictional care records are inserted into an existing database.
4. Verify accounts, residents, prescriptions, stock, dose history, drug catalogue, new pages and backups. Retain 3.0 as a rollback option. Do not run old and new servers against one database at once. The production migration and capacity review require a facility IT owner.

## New pages

| Page | Workflow |
|---|---|
| Shift handover | Create a handover with pending/overdue dose snapshot, open incident count, low-stock items and staff follow-up notes. Another admin/caregiver acknowledges it once. |
| Resident care | Enter BP (mmHg), glucose (mg/dL), temperature (°C), SpO2 (%), pulse (bpm), weight (kg); filter by resident/type, view trend of latest 30 observations, add daily care/fall/adverse-event/hospital notes, schedule and close visits. Values are documented, not diagnosed. |
| Medication reconciliation | Create a case with the external medicine list and an immutable-at-creation snapshot of active prescriptions. A doctor reviews the differences and documents findings; existing prescriptions are never automatically changed. |
| Stock reconciliation | Admin records actual units for a batch, reason and physical-count verification. If the stock changed since the screen was loaded, the request fails. Receipt, given-dose deductions and count changes are recorded in a ledger. No return/disposal authorization is implied. |
| Clinical documents | Doctor/admin can upload original prescription or discharge documents as encrypted attachments; authorized doctor/admin/caregiver downloads (caregiver read-only). PDF/PNG/JPEG up to 2 MB. Documents are not auto-executed or previewed. File signatures are checked but malware scanning is not provided. |
| Medication record | Filter electronic medication administration history by resident and dates. Print/Save as PDF through the browser. Original CSV export remains in Weekly reports (admin/doctor). |
| Identity & contacts | Admin edits emergency contacts; staff can print a QR resident card. The QR encodes CB-ID only. Pilot dose form supports camera/photo decoding when the browser provides BarcodeDetector, or manual/keyboard scanner input. The physical identity and package still require independent verification. |

## Encrypted documents (optional)

Install dependencies, generate a private key, store it in an approved secure secret store, then set the environment variable in the terminal before starting the app:

```powershell
py -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
$env:CAREBRIDGE_DOCUMENT_KEY = Read-Host 'Enter your saved document encryption key'
py app.py
```

Use the **same** key on every restart for that database. Store the key separately from the database and backups; loss of this key makes encrypted attachments inaccessible. Do not put the key into source code, screenshots, email or a public repository. The document payload is encrypted; title, resident linkage, and other metadata are in SQLite. The live database still needs encrypted host storage and authorized access. The existing encrypted backup key is separate. Use synthetic files for demonstrations.

## Mobile, accessibility and downtime

- Visit the application on a supported browser over HTTPS (localhost also qualifies for development). Use the browser's Install app / Add to Home screen option if offered. The included manifest and service worker implement an app shell; real handset install and OS-specific behavior need verification.
- The service worker caches **only** a generic downtime page; no clinical data or medication writes are cached or queued. If the server is unreachable, follow the approved paper/manual downtime procedure and reconcile afterwards. An already open browser can display stale data; do not rely on it when the connection has failed.
- Camera/photo code decoding uses native BarcodeDetector where available. The button will explain the manual fallback where unavailable. It is not a guarantee of live-video scanning across all devices.
- Settings → Larger text / high contrast toggles a local accessibility preference. No resident data is stored in localStorage.

## Audit and monitoring

- Audit trail shows hash-chain consistency to help detect edits, missing middle records or inconsistent links. Existing records are linked at migration; a database administrator can rewrite the entire chain or remove the final records and links. It is not an immutable signed or externally anchored ledger. Export and retain independently protected audit evidence according to local policy.
- `/health` is a minimal unauthenticated server/database liveness endpoint without patient details, useful for a self-hosted uptime monitor. It does not prove the reminder worker is healthy or that a medication has been administered.
- Existing Caddy/Docker Compose files are updated to include the community module and optional Python packages. HTTPS, email, backups and host monitoring need configuration and target testing. See README and PILOT_ACCEPTANCE.

## Deliberate boundaries / remaining work

This is a single-facility supervised pilot prototype, not a clinically validated or certified system. No paid APIs are mandatory. The local catalogue may start with illustrative entries; full RxNorm/CDCI integration is conditional on network availability and licensing. Clinical interaction coverage remains limited. This version does not implement family/pharmacist portals, PostgreSQL migration, TOTP/MFA, secure offline medication administration, FHIR export, native Excel export, local LLM, ntfy push, multilingual clinical translations, automated recall monitoring, medication correction/complex dosing workflows, or clinical observation alert thresholds. These remain planned features, not implemented claims. Existing browser print-to-PDF and CSV support are available. The standard-library HTTP server, SQLite, in-memory sessions and single-process lock require a production security and reliability review; a hash chain or encrypted attachment does not establish regulatory compliance. Use fictional records until facility approval and independent validation.
