# CareBridge 5.0 — India Edition

## Quick start (Windows PowerShell)

Extract the archive, open the `CareBridge_5_India` folder in VS Code, then run:

```powershell
py -m pip install -r requirements.txt
py app.py
```

Open http://127.0.0.1:8000. Demo accounts are `admin`, `doctor`, `caregiver`, each with `Demo@123`. All demo records are fictional. The server attempts the public RxNorm catalogue download automatically (internet required). Admin → Drug catalogue → Data sources provides download/retry and Indian file upload controls. For the optional Tesseract setup, encrypted documents, backup keys, email and supervised pilot mode see README.md and COMMUNITY_GUIDE.md.

## India edition features

- Language selector at sign-in and in the workspace header. English and eight draft Indian-language packs: Hindi, Kannada, Tamil, Telugu, Marathi, Bengali, Malayalam and Gujarati. 163 interface phrases in each pack; missing phrases fall back to English. Navigation, main headings, common dashboard/table controls and dose status options are included, not every screen sentence. English stays alongside translated dose outcomes and selected safety confirmations. No paid translation service, network translation or patient-data upload is used.
- Language preference is saved on that browser/device, not per account. The facility default applies after sign-in when the browser has no explicit selection. Select English at any time. Native-script fonts need to be available on the device. Install system language support or free Noto fonts if glyphs are missing; no font files are bundled.
- India settings page: name, state/union territory (all 36), district, six-digit PIN format, default language, privacy and emergency contacts. Only admin can change these settings. PIN validation is format only, not a live postal-directory lookup.
- Resident communication: record preferred language as free text, including Punjabi, Odia, Assamese, Urdu or any language not yet represented in the UI. Record communication needs and review from resident profile. Original medical text and resident data are preserved exactly; no clinical translation is inferred.
- IST clock: server dose scheduling, alerts, observation timestamps and audit times use UTC+05:30 independent of host timezone. Reference-provider retrieval timestamps remain UTC. Display dates use browser locale where applicable, while persisted scheduling dates are ISO. Calendar-input display still depends on browser settings.
- Phone-friendly medication round cards with direct record controls. No offline dose writes; downtime procedures remain required.
- Indian resources: NRCeS/CDCI release links, ABDM and CDSCO websites and national emergency number 112. These are reference links, not automated recall checking, an emergency dispatch integration or an ABDM connection. No Aadhaar/ABHA is collected or required.

## Drug catalogue

See DRUG_DATA.md. The prior Indian normalized CSV/TSV importer and RxNorm synchronization are retained. The complete Indian dataset is not bundled; obtain licensed files from NRCeS and normalize using the template. The app does not implement direct CDCI raw-package ingestion or a comprehensive clinical interaction database.

Official references:
- https://www.nrces.in/services/national-releases — CDCI and Drug Information Service Bundle; follow release-specific licence and access conditions.
- https://abdm.gov.in/ — ABDM information; an integration would require its applicable onboarding and consent processes.
- https://cdsco.gov.in/ — Indian pharmaceutical safety information.
- https://112.gov.in/ and https://www.mha.gov.in/emergency-response-support-system-erss — emergency service information. Use facility emergency procedures; the application does not dispatch help.

## Separate facilities and future expansion

CareBridge is self-hostable per facility, not a multi-tenant SaaS platform. For more than one old-age home, use independent instances, separate database files/volumes, distinct hostnames (cookies are scoped by host, not port), separate admin credentials, encryption keys, backup destinations and notification configurations. Each site's staff must only access its own deployment. Keep servers behind HTTPS and the facility's authorized network. Do not share a database file across deployments. Shared multi-facility management, PostgreSQL and centralized reporting require a separate architecture/security review. Do not expose the development HTTP server directly to the public Internet.

### Migrating existing records

A new demo database is recommended for demonstration. Back up any older database first. Older pilot databases store naive wall-clock timestamps. The new version refuses migration of an existing pilot DB unless the operator explicitly sets `CAREBRIDGE_CONFIRM_LEGACY_IST=1` after verifying **all prior local timestamps and schedules were already IST**. If they were not, do not set this flag; have an authorized engineer and clinical team reconcile timestamps and schedules with an audited migration before use. No automatic reinterpretation/conversion is provided. Keep backup and document keys separate and available. Older demo records may be regenerated instead of migrated.

### Localization maintenance

The dictionary is in `static/i18n.js`, with one object per original English interface key and a translation per language. `INDIA_LANGS` defines selector entries; `india.py` lists facility defaults. Add new language codes in both places. Only static UI strings should be passed to `tr()`. Keep medical values, drug names, units, dosage instructions, IDs, source labels, and safety source text unchanged. Never translate option values submitted to the backend. All language packs are draft and require qualified native-language review, particularly medicine status terminology and safety confirmations. The care assistant understands its existing English intents; multilingual clinical chatbot and multilingual OCR are not implemented.

## Pilot prerequisites

See PILOT_ACCEPTANCE.md. Review translations with local caregivers and clinicians; validate actual hardware/browser fonts, QR and OCR, clinical workflows, facility privacy notice, access controls, backup recovery, security and applicable Indian legal/regulatory requirements. This release is not clinically validated, legally certified, or ABDM-certified. The complete drug interaction database, MFA, FHIR/ABDM exchange, regional-language clinical documents and central multi-facility tenancy are not implemented. No paid software subscription is mandatory; infrastructure, professional review, licensed clinical data and operations may cost money.
