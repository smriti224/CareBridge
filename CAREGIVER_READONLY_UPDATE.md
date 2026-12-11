# CareBridge 9.7.2 — Caregiver read-only clinical access

This patch is cumulative over 9.7 and includes the 9.7.1 demo document deletion feature. Stop the server, back up the project and database, and extract the patch into the existing project folder containing `app.py`, replacing files. Keep `.venv`, `data`, existing encryption key and Ollama installation. No new dependencies or schema changes beyond the 9.7.1 deletion migration.

## Caregiver workflow
- Open More tools → Prescriptions. Search by resident or medicine. Expand Instructions to read the stored prescriber instructions. Caregivers cannot create, approve or discontinue prescriptions.
- Open More tools → Clinical documents. Select the filename to download and open the existing file locally. Caregivers cannot upload or delete documents. PDF/PNG/JPEG documents are encrypted in the database; downloaded copies are not encrypted by CareBridge. Use only trusted files and protect any downloaded copies.
- Open Care Assistant (under More tools in simplified mode). Choose Generative AI, select a resident and enable Include this resident's uploaded PDF text. This optional local retrieval is read-only, limited to the selected resident, and restricted to fictional demo workspaces. Existing PDF extraction, source limits and safety checks are unchanged.
- The same pages remain available in simplified caregiver mode without adding new tabs. Doctor and admin upload/delete permissions are unchanged (deletion only in demo mode). Family portal restrictions are unchanged.

## Permissions and security boundaries
This follows the existing facility-wide staff access model, not resident assignment-level access. Caregiver downloads are audited; current account state is verified at download. Document writes and prescription writes remain protected by the backend. Deleted documents remain unavailable to downloads and future PDF retrieval. Prior downloaded copies, backups and displayed AI answers are not revoked. Before real deployment, determine which staff need document access, define an access/retention policy and obtain clinical/privacy/security review. This prototype is not a clinical decision system. No changes to prescriptions occur via the chatbot.

## Launch
If document encryption was configured before, enter the same original key in PowerShell: `$env:CAREBRIDGE_DOCUMENT_KEY = Read-Host "Enter your encryption key"` then `./start.bat`. Use `./start_phone_demo.bat` instead for the existing separate phone demo. Refresh using Ctrl+F5. Keep the encryption key out of GitHub and do not create a new key for existing documents.

PDF RAG requires the existing optional pypdf installation (`setup_document_search.bat`) and running Ollama with `gemma3:4b`. Test with fictional records only. Actual model quality, Windows operation and physical phone testing remain to be verified.
