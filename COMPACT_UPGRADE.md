# CareBridge 9.7 — Compact workspace and reliability update

## Upgrade an existing 9.4, 9.5 or 9.6 installation (Windows)

Stop the running CareBridge server. Back up the entire working project directory, including `data`, and keep your existing document encryption key safe. Extract the cumulative 9.7 patch **into the directory containing `app.py`**, replacing matching files. Do not extract it into a second nested directory. Your virtual environment, scanner dependencies, Ollama model, database and custom `.gitignore` remain unchanged. Start with `start.bat` or `start_phone_demo.bat`, then use Ctrl+F5. No new core dependencies or database migration are required. `More tools` should appear in the sidebar. The complete project archive is for fresh installations, not for replacing a live data folder.

## What changed

- Role-specific shortcuts: 7–8 frequently used pages by default. Other existing pages are under More tools, remain available through Find anything, and automatically expand when selected. Family and simplified caregiver permissions remain unchanged.
- Catalogue search expands Paracetamol/Acetaminophen in either direction, respecting source filters and other terms. Exact OCR synonym detection retains the original text. This is not a new Indian brand database or automatic medicine identification.
- Restock planning uses earliest-expiry-first simulation to estimate uncovered units over the next 14 days for medicines projected to run out within 7 days. Expand the existing Inventory forecast details. It is a planning estimate, not an automatic purchase or administration instruction.
- Local AI checks all supported clinical keyword packs, screens generated numeric literals against the supplied snapshot, and rechecks account authorization after inference. Unsupported numeric literals cause standard fallback. Numeric membership is NOT complete fact-checking and cannot prevent every hallucination or unsafe response. Always verify source records.
- Optional document retrieval: structured SQLite records plus bounded keyword-ranked PDF excerpts. No FAISS, embeddings, semantic vector index, remote AI API or additional model download. Existing authorized document attachments are decrypted and parsed only on demand; no persistent plaintext index. Source excerpts show document ID and page. Demo-only, admin/doctor, explicitly selected resident, opt-in. No real patient records should be used in this prototype. Existing standard multilingual chatbot and scanner remain available.
- Browser alert improvements: generic reminders can be checked while a workspace is open but hidden, with browser permission; service worker notifications where supported. No patient names/medicines appear in OS notification bodies. Clicking focuses the workspace. This is not full Web Push: closed/suspended browsers, unsupported devices and network loss may prevent delivery. Do not depend on these alerts for time-critical care.

## Optional PDF retrieval setup

Run `setup_document_search.bat` once (installs pypdf in your existing .venv). This is not necessary for structured RAG or the rest of the project. Ollama with `gemma3:4b` must be running for generative responses. The existing encrypted attachment feature also requires cryptography and a valid `CAREBRIDGE_DOCUMENT_KEY` environment variable. Follow COMMUNITY_GUIDE.md. Use the SAME key for existing attachments; never regenerate or overwrite it. If this is a new fictional demo database with no encrypted attachments, create a key with:

```powershell
.\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Save that key securely, separate from the database. Do not put it in GitHub. In the same PowerShell window, enter your saved key and start the server:

```powershell
$env:CAREBRIDGE_DOCUMENT_KEY = Read-Host 'Enter your saved document encryption key'
.\start.bat
```

Sign in as doctor/admin, open More tools → Clinical documents, upload a synthetic PDF with selectable text for a resident. Doctor/admin/caregiver can use resident-scoped PDF retrieval (caregiver read-only). In Care Assistant choose Generative AI, select that resident, enable **Include this resident's uploaded PDF text (optional)**, and ask a question with terms present in the document. Expand Source records to verify. Search covers at most 3 latest PDFs, up to 5 pages and 12,000 extracted characters per PDF, max 3 excerpts, with a 6-second timeout per extraction worker. Keyword overlap is required. Image-only scans, corrupt files, encrypted PDF files and unsupported scripts may produce no text; use the original document. PDFs are not malware-scanned; never upload untrusted documents. The parser subprocess is timeout-bounded, not a hardened sandbox. PDF prompt injection and generated answer errors remain possible; no model actions or record modifications are enabled.

## Remaining limitations

No new tabs, no mandatory paid APIs, no FAISS or trained predictive ML, no fully validated clinical rule expansion, no cloud deployment, no multi-site database migration, no reliable push when closed. OCR and clinical safety rules remain limited; healthcare/security/translation validation remains necessary. Real Windows installation, actual Gemma inference, physical phones and OS-level notification delivery require end-to-end verification. See TEST_RESULTS.md for checks.
