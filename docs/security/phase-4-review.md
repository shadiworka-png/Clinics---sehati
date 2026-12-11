# Security review – Phase 4

Date: 2026-12-11. Scope: the medical record (`backend/apps/records`), consent, emergency access, the doctor/patient/admin web pages and the app's record screens and lock.

## Controls in place (with tests)

| Area | Control |
|---|---|
| One access rule | `apps/records/access.py` decides every doctor read: visits written at the doctor's own facility for patients it cares for (appointment, visit or desk registration), the whole record only with an active consent for that doctor or facility, or during that doctor's emergency access. Every doctor endpoint goes through `DoctorPatientView`, which also needs an active doctor role in an approved facility. A doctor with no relationship gets 404, so patient ids cannot be probed. |
| Who never reads records | Owners, receptionists, lab staff, pharmacists and platform admins get 403 on every record endpoint (permission matrix: 625 cases, every route × 9 roles; a test fails if a new route is missing). Owners see only "not justified" emergency outcomes for their doctors, without reason or patient. Admins see emergency reasons and patient ids to review them, never the record. |
| Writing | A visit needs an appointment with that doctor today (booked to done); one visit per appointment. Only the author edits, for 24 hours; each edit stores the previous text as an encrypted version. After that only the author adds addenda. Nothing is deleted. The medical profile can be changed only with the patient's consent; emergency access is read-only. |
| Consent by SMS code | 6-digit code, HMAC-hashed with the server key, compared in constant time, valid 10 minutes, 5 wrong tries close the request, a new request replaces the old code, at most 3 requests per patient per 10 minutes. The SMS names the doctor and clinic and holds no medical information. Codes for children go to the family account. Revocation takes effect on the next request. |
| Emergency access | Doctors only, for a patient their facility cares for, with a written reason (encrypted), 24 hours, read-only. SMS and push to the patient at once. Every use is in the admin review queue and in the patient's access log. |
| Encryption at rest | All free text (complaint, examination, plan, diagnosis notes, addenda, versions, profile, attachment titles, emergency reasons and review notes) uses the Fernet-encrypted fields; tests read the raw columns. ICD-10 codes and dates stay plain for later anonymous statistics. Files are encrypted before storage. Visit templates hold no patient data and are plain. |
| Files | PDF/JPEG/PNG only, recognised from the content (not the name), 10 MB limit, served after the access check with `Content-Disposition: attachment`, `nosniff` and `no-store`. Storage paths are never sent to clients. |
| Audit | Every read and write of medical data writes an audit row with ids only (test checks no medical text reaches the audit table). The patient's "who viewed my record" page is built from these rows. |
| Patient side | `me/record/…` returns only the account's own record or its dependents' (`?patient=`); anything else is 404. Patient uploads are marked "رفعه المريض" and need consent for doctors to see. |
| App | Medical screens ask for a 4-digit PIN or fingerprint when opened and after 5 minutes in the background; five wrong PINs sign out. The PIN is kept only as a salted SHA-256 hash in Keystore-backed secure storage and is forgotten on logout. `FLAG_SECURE` blocks screenshots and the recent-apps preview on medical screens. Medical data is fetched live and never written to the app cache. |
| Dependencies | `pip-audit` and `npm audit` report no known vulnerabilities. New Dart package: `local_auth` (Flutter team). |

## Accepted risks / follow-ups

1. **A clinic can create a care relationship by booking a patient** (the desk can book by phone number). That lets its doctors see their own clinic's notes and use emergency access, but every emergency use texts the patient and is reviewed by an admin. If abuse appears, emergency access can be limited to facilities marked as emergency departments.
2. **The app PIN is a screen lock, not encryption.** Someone who can read the app's secure storage on a rooted phone could guess a 4-digit PIN offline. Medical data is not stored on the phone, so this exposes only an unlocked session, which still needs the server tokens.
3. **Files are not viewable inside the app** (only listed); patients open them on the web. A viewer that does not write to disk can be added later.
4. **The ICD-10 Arabic labels** were written by us and are waiting for a doctor's review (the owner has the CSV).
5. **`OTP_REQUESTS_PER_IP`** is raised only in the CI end-to-end job because it signs in more than 10 test accounts from one address; production keeps 10 per 10 minutes.
6. **Earlier items stay open**: Phase 1 items 1–5, Phase 2 items 1–3 and Phase 3 items 2–4 and 6. Phase 3 item 1 (no app lock) is closed by this phase.
