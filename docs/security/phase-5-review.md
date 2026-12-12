# Security review – Phase 5

Date: 2026-12-12. Scope: labs and results (`backend/apps/labs`), the lab dashboard, the doctor's order form, the patient's labs tab on the web and in the app.

## Controls in place (with tests)

| Area | Control |
|---|---|
| Who sees what | Lab staff see only orders their lab received or that a patient chose for it (other labs get 404). Lab owners manage prices but get 403 on orders and results. Receptionists and pharmacists get 403 everywhere. The ordering doctor always sees their own orders; other doctors follow the Phase 4 record rules (same facility, consent, emergency). The patient and the family account see their own orders; anything else is 404. Permission matrix: every new route × 9 roles. |
| Values before release | Patients and doctors see result values only once the order is "ready". Lab staff see what they entered. |
| Ordering | Needs an appointment with that doctor today, active catalog tests only (1–20, no duplicates), and a visit only if it is the doctor's visit for that patient. |
| Order code at the lab | 8 characters from 31 unambiguous symbols (about 8.5×10¹¹ codes), plus the last 4 digits of the patient's (or family account's) phone. Lookups are limited to 10 per lab user per 10 minutes, and a successful lookup does not reset the limit (test). Only open, unexpired orders can be found. Codes are not secret medical data: the SMS names the tests but no results. |
| Status changes | One service (`apps/labs/orders.py`) with row locks; only the next step is allowed; every change writes a history row. Cancel only before the sample. Release needs every result or a report. Corrections after release need a reason, keep the old values (encrypted) and notify the patient and doctor. |
| Input | Number results must parse as finite decimals; text results are limited to 2,000 characters. Prices are whole YER, not negative; the price is fixed when the lab receives the order. Report files use the Phase 4 checks (type from content, 10 MB). |
| Encryption and audit | The doctor's note, result values, correction notes and old values are encrypted at rest (test reads the raw columns). Every read and change of an order is audited with ids only and shown in the patient's "who viewed my record". |
| App | Lab data is behind the app lock and read live, never cached. |
| Dependencies | No new packages. `pip-audit` and `npm audit` report no known vulnerabilities. |

## Accepted risks / follow-ups

1. **A report uploaded before release is visible as a record file.** The report becomes a record attachment at upload time, so the patient (and doctors allowed to see files) can open it before the lab presses "release". Labs normally upload and release together. If this matters, attachments linked to an unreleased order can be hidden.
2. **Reference ranges are adult defaults** written by us; they do not change by age or sex. A doctor should review the starter list (as with ICD-10), and labs may need their own ranges later.
3. **Anyone holding the code and the phone's last 4 digits can take the order at a lab** and see the patient's name, age, sex, tests and the doctor's note. This is the intended paper-free handover; the lookup is rate limited and audited.
4. **Choosing a lab is not binding**: another lab can still receive the order by code. This is deliberate (the patient may change their mind).
5. Earlier open items are unchanged (see the Phase 4 review).
