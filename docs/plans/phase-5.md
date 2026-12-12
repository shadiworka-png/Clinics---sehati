# Phase 5 – Labs and Test Results

Status: **Approved 2026-12-12 under the owner's standing approval** ("موافق على كل شيء": build and merge phases 5-8 with the recommended defaults). The defaults in section 5 are the decisions.

Goal: a doctor orders lab tests, the patient takes the order to any lab that offers them, the lab moves it through its workflow and enters results, and the results land in the patient's record with notifications to the doctor and the patient.

Done when: an order goes from doctor to lab and the result appears in the patient record (web and app), with tests for every status change and permission tests for every role.

## 1. Key design decisions

1. **New Django app `labs`.** Models:
   - `LabTest` (catalog): code, Arabic name, English name, sample type, unit, reference range (low/high, optional text range), result kind (number, text, or file only), active flag. A starter list of about 80 common tests is loaded by a command; admins can add and edit.
   - `LabOffer`: lab facility, test, price in YER, available flag, turnaround hours.
   - `LabOrder`: patient, ordering doctor (membership), facility of the doctor, optional visit, encrypted clinical note, priority (routine/urgent), chosen lab (nullable until picked), status, short pickup code, timestamps per status.
   - `LabOrderItem`: order, test, price at the time the lab received it, result value (encrypted), flag (low/normal/high, computed for numbers), result text (encrypted), entered by, entered at.
   - `LabOrderEvent`: order, status, actor, time, note. This is the status history.
   - A PDF result is a records `Attachment` linked to the order, so it is part of the record automatically.
2. **Status flow:** `ordered` → `received` → `sample_taken` → `in_progress` → `ready`. Every change is a single service call that checks the allowed next step and writes an event row. `cancelled` is possible before the sample is taken, by the doctor or the patient. A result corrected after `ready` keeps the old value in the history and is marked "عُدّلت النتيجة".
3. **Choosing a lab works without a smartphone.**
   - In the app or web, the patient sees labs that offer the ordered tests, with the total price in YER, the district and the expected time, and picks one.
   - At the lab counter, staff type the 8-character order code (sent by SMS when the order is made, and printed on the doctor's screen), plus the patient's phone last 4 digits. Receiving the order picks that lab.
4. **Who can see what:**
   - **Patient** (and the family account): all their orders, statuses, results.
   - **Ordering doctor:** their own orders and results, always (they asked for them).
   - **Other doctors:** lab results follow the Phase 4 record rules (same facility, consent, or emergency access).
   - **Lab staff:** only orders received by their lab, plus an order they look up by code and phone. They see the patient's name, age, sex, the tests and the doctor's clinical note. They never see the rest of the record.
   - **Owners** of a lab see counts and income per test later (Phase 7); no medical values. Receptionists and pharmacists see nothing.
5. **Results.** Numbers are checked against the reference range and flagged low/high; flags show in red. Text results and a PDF upload (10 MB, same checks as attachments) are both allowed. "Ready" needs every test to have a result or the PDF.
6. **Notifications.** When an order is ready: SMS + push to the patient (or family account), and push to the doctor plus a "نتائج جاهزة" list on the doctor's clinic page. The patient also gets the order code by SMS when the doctor creates the order.
7. **Encryption and audit.** Clinical notes and result values are encrypted. Every read of results and every status change is in the audit log, so it appears in the patient's "who viewed my record" page.

## 2. API additions (all under `/api/v1/`)

| Area | Endpoints |
|---|---|
| Reference | `lab-tests/?q=` (search catalog). Labs offering an order's tests: `me/lab-orders/{oid}/labs/`. |
| Doctor | `facilities/{id}/patients/{pid}/lab-orders/` (create, list), `…/lab-orders/{oid}/cancel/`, `…/lab-orders/{oid}/report/`, `facilities/{id}/lab-results/` (results ready for this doctor). |
| Lab | `facilities/{lab}/lab-offers/` (owner/lab staff set tests and prices), `facilities/{lab}/lab-orders/` (work list by status), `…/lab-orders/lookup/` (code + phone), `lab-orders/receive/` (by code), `…/{oid}/receive/` (chosen lab), `…/sample-taken/`, `…/start/`, `…/results/` (also corrections), `…/report/`, `…/release/`. |
| Patient | `me/lab-orders/` (list, `?patient=`), `me/lab-orders/{oid}/` (detail with results), `…/choose-lab/`, `…/cancel/`. |
| Admin | `admin/lab-tests/` (add/edit). |

## 3. Tests

- **Permission matrix:** every new endpoint × every role, including lab staff of another lab, a doctor who did not order, the owner of the lab, and a family account vs an unrelated patient.
- **Service tests:** every allowed and refused status change; cancel rules; code + phone lookup with attempt limits; flag calculation; "ready" needs all results; corrections keep history; audit rows; encrypted columns hold no plain text.
- **Web (Playwright, full stack):** doctor orders two tests → patient picks a lab → lab staff receive by code, take sample, enter results → doctor sees "ready" and the patient sees flagged results in the record.
- **App:** widget tests for orders, lab choice and results; the emulator flow picks a lab and shows a result.

## 4. Steps (one commit each, tests green before the next)

1. Models, migrations, test catalog with starter list and search, lab offers API, permission matrix entries.
2. Ordering by the doctor, order code SMS, cancel rules.
3. Lab choice by the patient and labs-for-tests search.
4. Lab workflow: lookup by code, receive, status changes with history.
5. Results: values, flags, PDF, ready, corrections, notifications.
6. Record integration: results in the patient record, doctor's ready list, access rules.
7. Web: doctor ordering panel, lab dashboard (offers, work list, results), patient orders and results, Playwright flow.
8. App: lab orders, lab choice, results, tests and emulator flow.
9. Security review, README, CHANGELOG, screenshots, PR.

## 5. Decisions (recommended defaults, applied under standing approval)

1. **Test catalog source:** a starter list of about 80 common tests (blood count, sugar, lipids, kidney and liver function, urine, malaria, typhoid, hepatitis, HIV, pregnancy) with Arabic names, admin-editable; a full list (for example LOINC) can be imported later.
2. **Who picks the lab:** the patient, in the app/web, or by walking into any lab with the code. The doctor can suggest a lab but cannot force one.
3. **Lab sees:** name, age, sex, tests and the doctor's note only.
4. **Results after "ready":** corrections allowed with a reason; history kept and shown.
5. **Self-ordered tests (no doctor):** not in this phase (the brief says the doctor orders).
6. **Prices:** shown to the patient when choosing; payment comes in Phase 7.
7. **Order expiry:** an order not received by any lab after 30 days expires.
