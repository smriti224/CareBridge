# Supervised evaluation / go-live gates

**Status: NOT APPROVED FOR REAL PATIENT CARE.** This is a software-engineering checklist, not clinical or legal certification. Use synthetic records until the relevant owners approve handling real patient data. The original clinical workflow remains the authoritative record until a supervised transition is independently approved.

| Gate | Owner | Evidence needed before approval |
|---|---|---|
| Scope and clinical accountability | Facility medical lead | Approved supported medication forms and workflow; documented exclusions; trained staff; manual fallback procedures |
| Drug knowledge | Pharmacist / doctor | Licensed or authoritative comprehensive drug-reference integration or documented mandatory independent external checks; verify every local rule; evaluate brand/combination/class matching; no inferred clearance |
| Identity and medicine verification | Nursing lead | Validated wristband/ID issuance, physical package workflow, correct patient/drug/strength/form/timing/dose checks; test duplicate/wrong-patient/wrong-package scenarios |
| Prescription workflow | Medical lead | Independent review capacity; contraindication handling; discontinuation and reconciliation; response to missing records; clinical documentation corrections and emergency exceptions |
| Alerts and reliability | Nursing lead + IT | Facility-specific thresholds, responsible staff, verified real SMTP/escalation delivery, downtime drill, monitor worker and server health, backup communication routes |
| Stock | Pharmacy lead | Physical count reconciliation, expired/recalled stock segregation, returns/disposal/adjustments process, batch and expiry verification; validate actual demand forecasts |
| Privacy and security | Facility privacy/security owner | Applicable legal/privacy assessment, data minimization, role matrix, access logs, encrypted disk/backup, secrets management, independent penetration testing, MFA/access segmentation if needed |
| Deployment | IT owner | HTTPS/certificates, restricted network, patching, capacity/load tests with concurrent staff, timezone/clock, access-revocation drill, disaster recovery and restore evidence |
| Data correction / audit | Clinical lead + IT | Approved correction workflow preserving original administration entries, tamper-resistant audit export, retention/deletion policy, restore test |
| Clinical validation | Independent clinical team | Representative scenarios with independently established ground truth; documented safety/accuracy criteria; user acceptance and clinical risk review; sign-off before use |

## Known remaining limitations

- The interaction/allergy checker is intentionally incomplete. Absence of a rule match is not evidence of safety. Local rules require professional review; no comprehensive commercial/clinical drug database is bundled.
- Risk and forecasting are heuristics, not clinically validated AI/ML. Chat is local lookup, not a diagnostic assistant.
- Browser notifications require an open page; email delivery needs provider credentials and target testing. No SMS or emergency paging.
- The prototype supports only scheduled whole oral tablets/capsules in pilot, not PRN, liquid/injection, variable doses or complex schedules. Medication reconciliation, physical counts, care notes, measurement history and eMAR are implemented. Clinical administration corrections, dedicated stock disposal/return workflows, and comprehensive clinical records remain out of scope.
- Independent approval is enforced between different accounts, not verification of the human identity or professional license; the facility must manage staff credentials and trust.
- Application data resides in SQLite without built-in live database encryption; audit rows have a hash-chain consistency check but are not independently immutable or externally anchored. Encrypt host storage, protect the server, and commission a security review. Backup files are encrypted only when configured.
- Infrastructure is single-instance, not high availability. Windows, live SMTP, Docker/TLS deployment and actual barcode hardware are not tested here. Real clinical validation is outstanding.

Record dated sign-off, unresolved risks, and a named owner for each gate. An automated unit or UI test is not a substitute for these approvals.

## Community Edition gates

Verify that each printed QR card is assigned to the correct resident, test camera/keyboard scanner fallbacks, conduct actual handset PWA installation and outage drills, review handover ownership, validate clinical document handling and encrypted-key recovery, confirm count adjustments and reconciliation against physical records, and verify report printing. The audit chain must be independently anchored/monitored for stronger tamper resistance. Clinical observation entry is descriptive only; it is not a triage or monitoring alarm system.

## India Edition additional acceptance

- Review all enabled language packs with qualified local staff; English fallback and clinical text must be understood.
- Validate facility IST clock and calendar rollover. For older pilot databases verify timestamp provenance before migration.
- Verify resident preferred language, emergency and privacy contacts, actual local fonts and mobile workflow.
- Review applicable Indian healthcare/privacy obligations and data hosting with the facility; reference links do not establish ABDM integration or compliance.

## Drug catalogue update acceptance
Verify live NLM retrieval and expected source count, verify approved CDCI normalized source and licence, test admin permissions, scheduled refresh, connectivity loss and rollback before real use. Confirm the database is not a clinical interaction engine and that the facility retains independent clinical checks.

## Smart scanner acceptance

- [ ] Facility tests native and live phone capture on approved HTTPS devices.
- [ ] Pharmacist verifies representative local brand, strength, batch and expiry extraction across languages, including faint and glossy packages.
- [ ] Verify that conflicting suggestions remain blank, unreadable details require manual entry, and every saved record matches the physical package.
- [ ] Review draft interface translations and regional field aliases; test all selected OCR languages.

## Family and due-alert acceptance (9.0)
- Document consent and permitted report scope; validate each family account against two or more residents, grant/revoke, reset and disable; confirm direct report URLs are denied outside scope and downloads have no internal notes. Verify print/Excel output for resident names in supported scripts. Test privacy practices for downloaded files.
- Set a synthetic schedule one minute ahead; confirm dashboard due at IST scheduled minute with open foreground browser, acknowledgement without outcome, and closure only when outcome is documented. Test connection loss, delayed refresh, notification permission denied, and server downtime; maintain independent approved medication-round procedures.
- Review native-language and bilingual labels with staff; verify all medication details remain unchanged. Check simplified mode does not bypass verification, and verify dark theme visibility for alert states.
