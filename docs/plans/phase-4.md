# Phase 4 – Unified Medical Record and Consent

Status: **Approved 2026-12-11.** Owner accepted all seven proposed answers in section 5.

Goal: every patient has one medical record that doctors add to at each visit. The patient controls which doctors and facilities can read it, sees every access, and emergencies are possible but always logged and reviewed.

Done when: a doctor records a visit (diagnosis, notes, attachment) for a checked-in patient; a doctor at another facility can read that history only after the patient grants consent; emergency access works, is logged, notifies the patient and appears in the admin review list; the patient sees their record and who accessed it, on the web and in the app; every read and write of medical data is in the audit log; permission tests cover every role.

## 1. Key design decisions (proposed)

1. **New Django app `records`.** No changes to booking rules. Models:
   - `MedicalProfile` (one per patient): blood type, chronic conditions, allergies, current long-term medicines.
   - `Visit`: patient, doctor, facility, optional appointment, date, complaint, examination, plan, follow-up date.
   - `Diagnosis`: visit, ICD-10 code, primary or secondary, optional note.
   - `Attachment`: patient, optional visit, encrypted file (PDF/JPEG/PNG, 10 MB), title, who uploaded it.
   - `Consent`: patient, granted to one facility or one doctor, how it was given (app, web or SMS code), start, end, revoked at.
   - `EmergencyAccess`: doctor, patient, written reason, start/end, review status, reviewer and review note.
   - `VisitTemplate`: a doctor's own prefilled visit text (for example "التهاب الحلق عند الأطفال").
   - `Icd10Code`: code, Arabic label, English label, active flag.
2. **Field-level encryption.** All free text (complaint, examination, plan, diagnosis notes, conditions, allergies, medicines, emergency reasons) uses the existing encrypted fields. Attachments are encrypted before storage (as licenses are today). ICD-10 codes and dates stay plain so the record can be filtered now and anonymous district statistics can be built in Phase 7.
3. **Who can see what:**
   - **The patient** (and the account that manages a dependent) sees the whole record, attachments, consents and the access log.
   - **A doctor writes** a visit only for a patient who has an appointment with them today (booked, checked in or with the doctor).
   - **A doctor reads**:
     - visits written at their own facility (continuity of care inside one clinic);
     - the full record (all facilities) only while the patient's consent for that doctor or facility is active;
     - or through emergency access.
   - **Receptionists, owners, lab staff and pharmacists** never see medical content. Owners see counts only. Platform admins do not see records; they see emergency-access reasons to review them.
4. **Consent at the clinic works without a smartphone.**
   - The doctor presses "طلب الاطلاع على السجل". The patient (or the family account for a child) gets an SMS with a 6-digit code and tells the doctor, who enters it. The same request appears in the app, where it can be accepted with one tap.
   - The patient can also grant or revoke consent from the app or the web at any time. Revoking takes effect immediately.
5. **Emergency access ("كسر الزجاج").**
   - A doctor states a reason and gets read-only access for 24 hours.
   - The patient (or family account) gets an SMS at once.
   - Each use is listed for platform admins to review (justified / not justified, with a note). The facility owner sees "not justified" outcomes for their doctors.
6. **Corrections, not deletions.** The author can edit a visit for 24 hours. After that only an addendum can be added. Every version is kept, and the patient sees "عُدّل" with the time.
7. **Audit.** Every read and write of medical data (profile, visit, attachment download, emergency access, consent change) goes into the existing append-only audit log, with ids only and no medical text. The patient's "who viewed my record" page is built from it.
8. **Doctor visit screen (web dashboard).**
   - Opened from today's queue.
   - Left side: patient summary (allergies first, in red), previous visits if allowed, or the consent request button.
   - Right side: the visit form with template picker, ICD-10 search (Arabic or English, typo tolerant like doctor search), attachment upload and "save".
   - Saving marks the appointment done if the doctor chooses.
9. **Patient side.** "سجلي الطبي" on the web and in the app: profile, visits with diagnoses, attachments (view/download), consents (grant/revoke), access log, pending consent requests. Patients can upload their own old reports, clearly marked "رفعه المريض".
10. **App security (deferred from Phase 3):**
    - A 4-digit PIN, with fingerprint where the phone has one, before showing medical screens and after 5 minutes in the background.
    - Screenshots and recent-apps previews are blocked on medical screens.
    - Medical data is not cached on the phone; it needs a connection, and appointments still work offline as today.
11. **ICD-10 list.** A starter list of about 400 conditions common in primary care in Yemen, with Arabic labels, loaded by a command. Admins can add and edit codes. A full licensed list can be imported later from a file without code changes.

## 2. API additions (all under `/api/v1/`)

| Area | Endpoints |
|---|---|
| Patient | `me/record/`, `me/record/visits/`, `me/record/attachments/` (+ upload), `me/consents/` (grant/revoke), `me/consent-requests/` (accept/decline), `me/record/access-log/`. Each also works for the account's dependents (`?patient=`). |
| Doctor | `facilities/{id}/patients/{pid}/record/`, `…/visits/` (create, edit within 24 h, addendum), `…/attachments/`, `…/consent-request/` (send SMS code) and `…/consent-request/verify/`, `…/emergency-access/`, `me/visit-templates/`. |
| Reference | `icd10/?q=` (search). |
| Admin | `admin/emergency-access/` (list, review). `admin/icd10/` (add/edit). |

## 3. Tests

- **Permission matrix**: every new endpoint × every role. This covers the doctor without consent, consent at another facility, revoked consent, expired emergency access, a receptionist, an owner, a manager for a dependent vs an unrelated patient, and admin.
- **Service tests**:
  - consent code expiry and attempt limits (same rules as login codes);
  - revocation takes effect at once;
  - the 24-hour edit window and addenda;
  - encrypted columns contain no plain text;
  - every read creates an audit row.
- **Web (Playwright, full stack)**:
  - a doctor at clinic A records a visit with a diagnosis and attachment;
  - a doctor at clinic B is refused, requests consent and enters the SMS code, then sees the visit;
  - the patient revokes, and the doctor is refused again;
  - emergency access is used and then reviewed by the admin;
  - the patient sees all of it in the access log.
- **App**:
  - widget tests for the record, consents, access log and PIN lock;
  - the emulator test is extended so the patient views the visit and revokes consent.

## 4. Steps (one commit each, tests green before the next)

1. Models, encryption, migrations, ICD-10 starter list and search, permission matrix skeleton.
2. Consent: grant/revoke, SMS-code request flow, in-app requests, and the single access check used by every record endpoint.
3. Visits, diagnoses, medical profile, templates, 24-hour edits and addenda, audit on every read.
4. Attachments: encrypted upload and download, size and type checks.
5. Emergency access, notifications, admin review.
6. Patient record, consents and access-log API (self and dependents).
7. Web: doctor visit screen, patient record pages, admin review page, Playwright flow.
8. App: record, consents, access log, PIN/fingerprint lock, screenshot blocking, tests and emulator flow.
9. Security review, README, CHANGELOG, screenshots, PR.

## 5. Owner decisions (2026-12-11: all defaults in brackets accepted)

1. **Consent scope:** does a patient's permission cover the whole facility or only one doctor? [The patient chooses. The default button is "this facility", because patients often see a different doctor in the same clinic.]
2. **Consent duration:** [Until the patient revokes it. "For this visit only (24 hours)" is offered as a second choice.]
3. **Own facility's notes:** can doctors at the same facility read visits written at that facility without asking? [Yes, for continuity of care. Other facilities' notes need consent.]
4. **Emergency access:** [Doctors only; 24 hours; read-only; patient gets an SMS at once; platform admin reviews every use.]
5. **ICD-10 Arabic labels** (SPEC open question 5): [Start with our list of about 400 common conditions, with Arabic labels for you or a doctor you trust to check. Import a full official list later if you can get a licensed copy, for example from the Ministry of Public Health or WHO EMRO.]
6. **Private doctor notes:** should doctors be able to write notes the patient cannot see? [No. The patient sees everything in their record. This is simpler and builds trust.]
7. **App lock:** [4-digit PIN plus fingerprint, asked when opening medical screens and after 5 minutes in the background.]
