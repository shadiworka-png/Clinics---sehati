# Phase 1 – Accounts, Roles and Facilities

Status: **Approved 2026-12-10.** Owner accepted all six proposed answers in section 7.

Goal: users can sign up, and facilities can register and be approved.
Done when: a facility owner registers, the admin approves, the owner adds a doctor and a receptionist, and permission tests pass for every role.

## 1. Key design decisions (proposed)

1. **Custom user model keyed by phone number** (E.164, Yemen `+967`). Must exist before real data, so Phase 0 dev databases are reset once (`docker compose down -v`). No production data exists yet.
2. **Roles**: Platform Admin is a flag on the user. Facility roles (Owner, Receptionist, Doctor, Lab Staff, Pharmacist) come from `StaffMembership(user, facility, role)`, so one person can hold different roles in different facilities. Patient = user with a `Patient` profile.
3. **One permission layer** (`apps/access`): every view declares the roles allowed and is scoped to the facility in the URL or object; querysets are filtered by membership, never trusted from the client.
4. **OTP login**: 6-digit code, stored hashed, valid 5 minutes, max 5 tries per code. Limits: 3 codes per phone per 10 minutes and per-IP throttling; 15-minute lockout after repeated failures. Codes never logged. SMS goes through an `SMSProvider` interface; dev uses a console/mock provider.
5. **Sessions**: JWT (SimpleJWT), 15-minute access token, rotating refresh token with blacklist. The web dashboards keep tokens in **httpOnly cookies** through Next.js server route handlers, so browser JavaScript never sees them (XSS-safe).
6. **2FA for admins and facility owners**: TOTP authenticator app (pyotp) as the second step after SMS OTP, with one-time recovery codes. Enforced server-side: these roles get no access token until the second step passes.
7. **Family accounts**: a `Patient` can have dependents (`Patient.manager` → managing user). Dependents have no login of their own; the manager acts for them. Every dependent action is audited with both identities.
8. **Files**: MinIO added to Docker Compose; license uploads go to S3-compatible storage with private ACL, short-lived signed URLs, type check by content (PDF/JPEG/PNG), 5 MB limit.
9. **Audit log**: append-only `AuditLog` (actor, acting-for patient, action, object, facility, IP, request id, time). Updates and deletes blocked at database level. Phase 1 logs auth events, admin decisions, staff changes, and any read/write of patient data.
10. **Arabic normalization** utility (hamza, taa marbuta, alef maqsura, tashkeel, tatweel) built now and reused by duplicate detection here and search in Phase 2.
11. **Money**: prices stored as whole Yemeni Rials (integer), no currency conversion anywhere.

## 2. Django apps and data models

| App | Models |
|---|---|
| `accounts` | `User` (phone, full name, is_platform_admin, is_active, totp fields), `OTPChallenge`, `RecoveryCode` |
| `patients` | `Patient` (user nullable for dependents, manager, full name, normalized name, date of birth, sex, phone), `PossibleDuplicate` (patient A, patient B, reason, status) |
| `facilities` | `Facility` (type: clinic/lab/pharmacy, Arabic name, district, address, phone, status: pending/needs_info/approved/rejected/suspended), `FacilityLicense` (file, uploaded at), `FacilityReview` (admin, decision, message), `Specialty` (seeded Arabic list), `Service` (facility, name, price YER, duration minutes) |
| `staff` | `StaffMembership` (user, facility, role, active), `Doctor` (user, specialties, license number, bio), `WorkingHours` (doctor membership, weekday, start, end) |
| `audit` | `AuditLog` |
| `access` | permission classes and helpers (no models) |

## 3. API endpoints (all under `/api/v1/`)

Auth: `POST auth/otp/request`, `POST auth/otp/verify` (sign up or log in), `POST auth/2fa/verify`, `POST auth/2fa/setup`, `POST auth/token/refresh`, `POST auth/logout`, `GET/PATCH me`.

Patients: `GET/POST me/dependents`, `GET/PATCH me/dependents/{id}`, `POST facilities/{id}/patients` (receptionist registers a walk-in/phone patient; returns possible duplicates).

Facilities (owner): `POST facilities` (register), `POST facilities/{id}/licenses`, `GET/PATCH facilities/{id}`, `POST facilities/{id}/resubmit`, `GET/POST/DELETE facilities/{id}/staff`, `GET/POST/PATCH facilities/{id}/doctors`, `GET/POST/PATCH/DELETE facilities/{id}/services`, `GET/PUT facilities/{id}/doctors/{d}/hours`, `GET specialties`.

Admin: `GET admin/facilities?status=pending`, `POST admin/facilities/{id}/approve|reject|request-info`, `GET admin/users`, `PATCH admin/users/{id}` (deactivate), `GET admin/stats`, `GET admin/duplicates`, `POST admin/duplicates/{id}/resolve`.

All list endpoints paginated; every endpoint in OpenAPI.

## 4. Web screens (Arabic RTL)

1. Login: phone → SMS code → authenticator code (admins/owners).
2. Facility registration wizard: owner details, facility details, license upload, review status page (pending / needs info / rejected with reason).
3. Owner dashboard: facility profile, staff list (add by phone, assign role), doctors (specialties, hours), services and prices.
4. Admin dashboard: pending facilities queue, facility review page (view license, approve / reject / request info), users list, basic stats, possible duplicates.

Patients sign up through the API in Phase 1 (tested); their app screens come in Phase 3.

## 5. Tests

- Unit: phone validation, OTP generation/expiry/attempt limits, lockout, TOTP, Arabic normalization, duplicate matching, working-hours validation (no overlaps, end after start).
- API: every endpoint, success and failure paths.
- **Permission matrix**: one parametrized test runs every endpoint as each of the 7 roles plus anonymous and a member of a *different* facility, asserting allowed/denied. Cross-facility access must always fail.
- Audit: each audited action writes exactly one log row; log rows cannot be updated or deleted.
- E2E (Playwright): owner registers facility → admin approves → owner adds doctor and receptionist → receptionist logs in.
- Seed command with fake Arabic names and `+967 7X XXX XXXX` style fake numbers.

## 6. Steps (one commit each, tests green before the next)

1. Custom user, Arabic normalization, audit app.
2. OTP auth, JWT, rate limits, lockout, SMS interface.
3. TOTP 2FA for admins and owners.
4. Patients and dependents, duplicate detection.
5. Facilities, licenses (MinIO), admin review flow.
6. Staff, doctors, specialties, services, working hours.
7. Permission matrix tests.
8. Web: auth cookies + login screens.
9. Web: registration wizard, owner dashboard, admin dashboard.
10. E2E test, seed data, security review (incl. CSP from Phase 0 follow-ups), docs.

## 7. Owner decisions (2026-12-10: all defaults accepted)

1. **License documents:** which documents must a facility upload (Health Office license, commercial registration, ID)? Default: one or more files, any of those.
2. **Districts:** use the official list of Taiz districts as a fixed choice (recommended, needed for Phase 2 search), or free text?
3. **Specialties:** I will seed a standard Arabic list (≈30 specialties). Do you have your own list?
4. **Doctor verification:** does the admin also verify each doctor's medical license number, or only the facility?
5. **Dependents:** any age limit, or can adults (e.g. elderly parents) be dependents too? Default: no limit.
6. **Service prices:** fixed price per service, or allow a range ("from–to")? Default: fixed.
