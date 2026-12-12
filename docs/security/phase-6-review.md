# Security review – Phase 6

Date: 2026-12-12. Scope: drug catalog, pharmacy stock, prescriptions and dispensing (`backend/apps/pharmacy`), the pharmacy dashboard, the doctor's prescription form, the patient's prescriptions tab on the web and in the app.

## Controls in place (with tests)

| Area | Control |
|---|---|
| Who sees what | Pharmacists see a prescription only after finding it by code and phone (for 24 hours) or after dispensing it (history). Other pharmacies get 404. Pharmacy owners manage stock but get 403 on prescriptions. The prescribing doctor always sees their own prescriptions; other doctors follow the Phase 4 record rules (same facility, consent, emergency). The patient and the family account see their own; anything else is 404. Templates are private to the doctor who made them. Permission matrix: every new route × 9 roles. |
| No double dispensing | Dispensing locks the prescription and its items (`select_for_update`); each line may give at most what is still due; a database check also refuses `dispensed > quantity`. A test runs two pharmacists at the same moment from two pharmacies: exactly one succeeds, the other gets 409. Dispensed, cancelled, expired or out-of-date prescriptions are refused. |
| Prescribing | Needs an appointment with that doctor today; 1–15 active catalog drugs, no duplicates; quantity 1–99 packs; a visit only if it is the doctor's visit for that patient. Only the prescribing doctor can cancel, and only while something is still due. |
| Prescription code | 8 characters from 31 unambiguous symbols plus the last 4 digits of the patient's (or family account's) phone. Lookups are limited to 10 per pharmacist per 10 minutes and a successful lookup does not reset the limit (test). Only open, valid prescriptions can be found. The SMS names the medicines and the code; it is not a secret beyond that. |
| Excel upload | Owner or pharmacist only; `.xlsx` only, at most 2 MB, at most 20 MB unpacked (zip-bomb test), at most 3,000 rows; parsed read-only with values only (no formulas run) and XML through `defusedxml`. Bad rows are reported by row number; nothing outside the stock table changes. |
| Encryption and audit | The doctor's note, item instructions and dispense notes are encrypted at rest (test reads the raw columns). Every issue, cancel, lookup, read and dispense is audited with ids only and shown in the patient's "who viewed my record". Stock changes are audited without patient data. |
| Public data | The pharmacy list for a prescription shows only approved pharmacies, their reported stock state and when it was updated. Stock holds no patient data. |
| App | Prescription data is behind the app lock and read live, never cached. |
| Dependencies | `openpyxl` and `defusedxml` added (backend). `pip-audit` and `npm audit` report no known vulnerabilities. |

## Accepted risks / follow-ups

1. **Anyone holding the code and the phone's last 4 digits can open the prescription at a pharmacy** and see the patient's name, age, sex, medicines and the doctor's note. This is the intended paper-free handover (a family member often collects medicines). Lookups are rate limited and audited.
2. **Controlled medicines** (for example tramadol, diazepam) are prescribed and dispensed like any other medicine. The plan moves special rules (single dispense, ID check, reports) to Phase 8.
3. **Stock is self-reported** and can be out of date; the patient sees when each pharmacy last updated it and is told to call first.
4. **The drug starter list was written by us** from the WHO essential medicines list. A pharmacist should review names, forms and strengths before the pilot; a Yemen list can be imported later.
5. **No drug interaction or allergy checks** yet. The doctor sees the allergies at the top of the visit screen (Phase 4).
6. Earlier open items are unchanged (see the Phase 5 review).
