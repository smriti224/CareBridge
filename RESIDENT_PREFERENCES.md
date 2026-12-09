# CareBridge 9.4 — caregiver-editable preferences

Open **Residents → Care preferences** on a resident card, or **View details → Edit preferences**. Available to administrators, doctors and caregivers, including simplified caregiver mode. Fields: preferred language, communication notes, personal preferences, daily routine, assistance preferences. These are non-clinical preferences, not medical instructions. Existing profile notes, clinical conditions, allergies, prescriptions and administration history are unchanged. Family accounts cannot read or edit these internal preferences. Native-script text is stored unchanged; new field labels may fall back to English.

The last editor and IST timestamp are displayed on the resident profile. The audit records the resident ID, actor and changed field names, not the contents or a full version history. A revision counter prevents stale preference submissions from overwriting another edit (including the administrator's existing communication editor). If an edit is rejected, close the form, refresh and review the current values before trying again.

## Updating an existing installation (9.3)
Stop CareBridge, back up the entire folder including data, then extract the 9.4 preferences update into the existing project folder. Replace `india.py`, `static/app.js` and `static/style.css`. No dependencies changed. The server adds the new columns automatically on startup. Use your usual launcher and refresh the browser. The patch does not include a database or virtual environment. The complete ZIP starts a fresh workspace when extracted separately.

## Verification
67/67 automated tests passed locally (63 previous plus 4 new). A Chromium mobile-sized harness connected to the local backend tested editing and viewing the preferences in simplified caregiver mode, native-script input, preserved allergy information, no horizontal document overflow, and no uncaught JavaScript errors. Physical phones and Windows installation were not tested in this environment. This remains a supervised evaluation prototype; preference notes must not replace approved clinical care instructions.
