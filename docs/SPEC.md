# Sehati Unified Platform – System Specification

منصة صحتي الموحدة

> **Origin.** The owner did not have a separate specification document. This file was written from the owner's build brief (project thread, 2026-12-10) and is now the source of truth. Anything marked **[Decision]** was chosen by the engineering team on the owner's instruction ("do these things yourself") and can be changed by the owner. Anything marked **[Open]** still needs an owner answer before the phase that depends on it.

## 1. Product

Sehati is a digital health platform for Yemen, piloting in **Taiz Governorate**. It connects **patients, clinics, labs and pharmacies** around a **consent-based unified medical record**.

### 1.1 Context and constraints
- All user-facing UI is **Arabic, RTL**. Code, comments, commits and docs are English.
- Users often have **low-end Android phones, weak internet and frequent power cuts**.
- Many patients book through **clinic staff, WhatsApp or phone**, not only the app.
- Currency is **Yemeni Rial (YER)**. Never assume one exchange rate (rates differ between regions; store amounts in YER only, never convert implicitly).
- Data is medical and sensitive. Security and privacy are requirements.

### 1.2 Out of scope
Insurance claims, hospital system integrations, AI diagnosis, non-Arabic patient UI.

## 2. Users and roles

| Role | Scope | Summary |
|---|---|---|
| Platform Admin | platform | approves facilities, manages users, plans, reports |
| Facility Owner | own facility | registers facility, manages staff, services, prices, hours |
| Receptionist | facility | runs queue, books on behalf of patients |
| Doctor | facility (may work in several) | visits, diagnoses, lab orders, prescriptions |
| Lab Staff | lab facility | processes lab orders, uploads results |
| Pharmacist | pharmacy facility | inventory, dispensing |
| Patient | self + dependents | search, booking, queue, record, consent |

- Role-based access enforced **on the server** for every endpoint, **scoped by facility**.
- One user may hold several memberships (e.g. doctor in two clinics).
- **Family accounts:** one phone number manages dependents (children, elderly).
- Facility types: clinic, lab, pharmacy. **[Decision]** a facility has one type; a clinic with an in-house lab registers two facilities under the same owner.

## 3. Functional requirements by phase

### Phase 0 – Foundation
Monorepo (`backend/`, `web/`, `mobile/`, `docs/`, `infra/`); Docker Compose with Django, PostgreSQL, Redis, Celery, Next.js; settings for dev/test/prod; Next.js RTL + Arabic font + i18n + base design system; CI (lint, tests, dependency scan); health check and logging.
Done when `docker compose up` runs everything, CI passes, an Arabic RTL home page loads.

### Phase 1 – Accounts, roles and facilities
Models: User, Patient, Facility, Doctor, StaffMembership, AuditLog. Phone + OTP sign-up/login (mock SMS in dev). Seven roles above. Family accounts. Facility registration with license upload; admin approve / reject / request info. Owner adds staff and doctors, specialties, services, prices (YER), working hours. Admin dashboard: pending facilities, users, basic stats. Possible-duplicate patient detection (name + date of birth + phone).
Done when an owner registers, admin approves, owner adds a doctor and receptionist, and permission tests pass for every role.

### Phase 2 – Search, booking and live queue (MVP)
Search by specialty, doctor, facility, district with Arabic-aware matching. Public facility and doctor profiles. Booking: scheduled slot or join today's queue. Live queue advanced by the receptionist with one tap; estimated wait from average consultation time. Real-time updates (WebSocket, polling fallback). Notifications (confirmation, "3 patients ahead", cancellation) by SMS and push. Receptionist books for walk-in/phone patients. Offline receptionist queue screen with sync and conflict rules. No-show tracking and per-facility cancellation rules. Facility dashboard: today's queue, bookings, no-shows, average wait.
Done when the full patient flow works with live updates and notifications, and a receptionist can run a full day offline and sync; end-to-end Playwright test included.

### Phase 3 – Patient mobile app
Flutter, Arabic RTL, < 20 MB, Android 8+. OTP login, search, booking, live queue, notifications, family members, caching for weak connections.

### Phase 4 – Unified medical record and consent
Models: MedicalProfile (blood type, chronic conditions, allergies), Visit, Diagnosis (ICD-10 with Arabic labels), Attachment, Consent. Patient grants/revokes access per doctor or facility. Emergency access allowed, logged, flagged for review. Doctor visit screen with templates. Patient sees their record and who accessed it. Field-level encryption.

### Phase 5 – Labs and results
Test catalog; labs set offered tests and prices. Doctor orders; patient picks lab. Status: received → sample taken → in progress → ready. Results as structured values or PDF, auto-attached to the record. Notifications to doctor and patient.

### Phase 6 – E-prescriptions and pharmacies
Drug catalog (generic + brand). Prescription templates. Pharmacy inventory as available / limited / unavailable, manual entry and Excel upload. Patient sees pharmacies with stock. Full or partial dispensing; no double dispensing.

### Phase 7 – Payments, billing, reports
Cash payments; Arabic invoices and receipts. Payment-provider interface for local mobile wallets (mock only until owner picks providers). Facility subscriptions and plans. Reports with Excel export. Anonymized aggregate health stats by district.

### Phase 8 – Hardening and launch
Security review and pen-test checklist; load testing; encrypted daily backups with tested restore; monitoring, error tracking, uptime alerts; Arabic terms and privacy pages and consent screens; deployment guide and runbook.

## 4. Non-functional requirements

### 4.1 Security
- RBAC on server for every endpoint, scoped by facility.
- TLS in transit; encryption at rest for sensitive fields and files.
- Audit log for every read or write of medical data.
- OTP rate limiting, login lockout, input validation, OWASP Top 10 protections.
- 2FA for admins and facility owners. **[Decision]** TOTP authenticator app as second factor (SMS OTP is already the first factor).
- No medical data in logs. Secrets only in environment variables.

### 4.2 Arabic and RTL
- All UI text from translation files, never hard-coded.
- Arabic-aware search: normalize hamza forms (أ إ آ ٱ → ا, ؤ → و, ئ → ي), taa marbuta (ة → ه), alef maqsura (ى → ي), strip tashkeel and tatweel.
- Small screens, simple wording, icons next to text.
- **[Decision]** Font: IBM Plex Sans Arabic, self-hosted (no dependency on Google Fonts at runtime).
- **[Decision]** Staff and admin dashboards are Arabic only, same as the patient UI.
- **[Decision]** Arabic-Indic digits are not forced; Western digits are used for phone numbers and amounts, matching common usage in Yemeni SMS and receipts. **[Open]** confirm.

### 4.3 Low connectivity
- Small payloads, pagination, gzip compression.
- Staff queue actions work offline and sync later (from Phase 2). **[Decision]** dashboards are built as a PWA-capable Next.js app so offline support can be added in Phase 2 without a rewrite.
- SMS fallback for critical notifications.

### 4.4 Code quality
Modular Django apps per domain, type hints, ruff, black, mypy, OpenAPI docs.

## 5. Technology

| Area | Choice |
|---|---|
| Backend | Python 3.12, Django 5.2 LTS **[Decision]**, Django REST Framework |
| Database | PostgreSQL 16 **[Decision]** |
| Web | Next.js (TypeScript, App Router), next-intl, Tailwind CSS |
| Mobile | Flutter (Phase 3) |
| Auth | phone + SMS OTP, JWT (SimpleJWT) |
| Jobs | Celery + Redis (+ Celery beat for scheduled jobs) |
| Live updates | **[Decision, owner-approved 2026-12-11]** Django Channels over Redis, Django served by uvicorn (ASGI) |
| Notifications | SMS gateway interface (mock in dev), Firebase push |
| Storage | S3-compatible in staging/production. **[Decision]** Development uses local disk (MinIO community edition was archived in 2025). Sensitive files are encrypted by the app before storage. |
| Dev env | Docker Compose |
| Tests | pytest, Playwright |
| CI | GitHub Actions: lint, type checks, tests, pip-audit, npm audit, gitleaks |

## 6. Open questions

1. **[Open] Hosting and data residency** (also decides the S3-compatible storage provider). Cloud outside Yemen or a server in-country? Any legal requirement for data to stay in Yemen? Needed by Phase 8; affects backups and TLS setup.
2. **[Open] SMS gateway provider** for Yemen (needed before pilot; mock until then).
3. **[Open] Mobile wallet providers** (Phase 7). Until chosen, Phase 7 ships the provider interface with a mock wallet (see §13).
4. ~~Digit style~~ – decided 2026-12-11: Western digits (see §9).
5. ~~ICD-10 Arabic labels source~~ – decided 2026-12-11: starter list of about 400 common conditions with Arabic labels, admin-editable; a licensed full list can be imported later (see §10).
6. ~~Drug catalog source~~ – decided 2026-12-12: starter list of about 120 WHO essential medicines with Arabic names, admin-editable; a Yemen list can be imported later (see §12).
7. **[Open] District list** for Taiz (Phase 2 search): official list to seed.

## 7. Phase 1 decisions (owner, 2026-12-10)

- License documents: any of Health Office license, commercial registration, ID; one or more files.
- Districts: fixed official list of the 23 Taiz districts.
- Specialties: standard Arabic list (32), editable by admins later.
- Admin verifies facilities only, not each doctor's license number.
- Dependents: no age limit (children and elderly parents).
- Service prices: fixed price per service, whole Yemeni Rials.

## 8. Phase 2 decisions (owner, 2026-12-11)

- Queue order: checked-in scheduled patients are ordered by appointment time among walk-ins (by join time); arrivals after the grace period go to the end.
- Booking window: 14 days ahead, per-facility setting.
- Cancellation up to 2 hours before; 15-minute grace; 3 no-shows in 90 days pause online booking at that facility for 30 days (desk booking still allowed).
- SMS only when the patient has no app/push, plus always for facility cancellations and desk bookings for patients without the app.
- Remote queue joining allowed while the queue is open, one active place per patient per doctor; facilities can turn it off.
- No WhatsApp integration in Phase 2; desk records source "WhatsApp".

## 9. Phase 3 decisions (owner, 2026-12-11)

- Push: Firebase project owned by the owner; until its files are provided the app relies on SMS and the live page.
- Distribution: build both Play bundle (AAB) and direct APK; store listing decided in Phase 8.
- App name "صحتي", Android application id `ye.sehati.patient` (permanent after first public release).
- No app lock in Phase 3; PIN/fingerprint lock comes with medical records in Phase 4.
- Digits: Western 0–9, as on the web (closes open question 4).
- The app is for patients only; staff use the web dashboard.

## 10. Phase 4 decisions (owner, 2026-12-11)

- Consent scope: the patient chooses facility or single doctor; default "this facility".
- Consent lasts until revoked; "this visit only (24 hours)" is offered too.
- Doctors at the same facility read visits written there without consent; other facilities need consent.
- Emergency access: doctors only, 24 hours, read-only, immediate SMS to the patient, every use reviewed by a platform admin.
- ICD-10: starter list of about 400 common conditions with Arabic labels for the owner (or a trusted doctor) to check; full licensed list importable later.
- No private doctor notes: the patient sees the whole record.
- App lock: 4-digit PIN plus fingerprint on medical screens and after 5 minutes in the background.

## 11. Standing approval and Phase 5 decisions (owner, 2026-12-12)

- Standing approval: the owner approved building and merging phases 5 to 8 with the engineering team's recommended defaults, without a separate approval per phase. Work still stops for failing CI, for anything that needs the owner's accounts, secrets or payments, and for choices that change the project's goal. Go-live (Phase 8) stays the owner's decision.
- Test catalog: starter list of about 80 common tests with Arabic names, admin-editable; a full list can be imported later.
- The patient picks the lab (app/web, or by giving the order code at any lab counter). The doctor cannot force a lab.
- Lab staff see the patient's name, age, sex, the ordered tests and the doctor's note, never the rest of the record.
- Results can be corrected after "ready" with a reason; history is kept and shown.
- No self-ordered tests in Phase 5. Prices are shown when choosing a lab; payment comes in Phase 7.
- Orders not received by any lab expire after 30 days.

## 12. Phase 6 decisions (standing approval, 2026-12-12)

- Drug catalog: about 120 common WHO essential medicines with Arabic names and a few trade names, admin-editable.
- Prescriptions are valid for 30 days and need an appointment with the doctor that day.
- Partial dispensing is allowed, across pharmacies, until nothing is due; a dispense can never exceed what is due.
- Pharmacists find a prescription by its code and the last 4 digits of the patient's phone; they see name, age, sex, items and the doctor's note only.
- Stock is three states (available, limited, unavailable), entered by hand or uploaded from Excel. No medicine prices in this phase. Controlled medicines get no special handling yet (Phase 8 item).

## 13. Phase 7 decisions (standing approval, 2026-12-12)

- Invoices and receipts are print-ready Arabic web pages; amounts in whole YER; gapless numbering per facility and year.
- Issued invoices never change; the owner can void before any payment, and refunds are separate rows (owner only).
- Payment provider interface with a mock wallet and signed, replay-safe webhooks; real wallets after the owner chooses them.
- Plans and subscriptions are managed by the admin; in the pilot an ended subscription only shows a warning.
- Facility and admin reports with Excel export; anonymized diagnosis counts per district and month for the admin, cells under 5 patients hidden.

## 14. Phase 8 decisions (standing approval, 2026-12-12)

- Build without payment providers; wallets and the SMS gateway are added later as configuration (owner, 2026-12-12).
- Production stack on any Linux server with Docker: Caddy (automatic TLS), PostgreSQL, Redis, backend, worker, beat, web, backups and Uptime Kuma.
- Nightly backups of the database and files, encrypted with `age` to an offline key; 14 daily and 8 weekly copies; restore tested in CI.
- Sentry-compatible error tracking (off until a DSN is set) with medical data scrubbed; health checks for worker, beat and backup age.
- Arabic terms and privacy pages, versioned, accepted on first sign-in; drafts for legal review before launch.
- Load target for the pilot: 200 concurrent users, p95 under 800 ms.
- Controlled medicines: dispensed in one go with an ID check.
- As built: users accept the terms on the sign-in screen ("continuing means you accept"); a gate asks again only after a new version. The record-sharing explainer shows once before the first look at the record.
- As built: any HTTPS SMS gateway works by configuration (`HttpSMSProvider`); wallets need a small adapter each (`docs/ops/providers.md`).
- As built: one bounded database connection pool per backend process (the load test showed persistent per-thread connections exhausting PostgreSQL under ASGI).
- As built: the Django admin site is not published by the proxy.

## 15. Platform commission (owner request, 2026-12-12)

- The platform admin sets the platform's cut per service type: bookings and appointments, other clinic services, labs and pharmacies.
- A rule is a percent (two decimals), an optional fixed fee per invoice and an optional cap. Rounded half up to whole YER.
- A rule is a platform default or one facility's override; the override wins for that facility and type.
- Who bears it: the facility (taken from its income, the invoice does not change) or the patient (a "platform service fee" line is added to the invoice).
- Rules start on a date (today or later) and can be ended; they are never edited, and a rule that has not started can be deleted. The commission is fixed on each invoice when it is issued; voided invoices owe nothing.
- Earnings report for the admin by service type, facility and month, with Excel export; "collected" is the platform's share of money actually paid. Facility owners see the commission on their own report.
- Settlement terms per facility, as negotiated by the owner (2026-12-12): statement period (weekly Saturday to Friday, monthly, quarterly, or by hand), payment method (cash, bank transfer, wallet, remittance, offset), days to pay, and payment details. Without terms: monthly, cash, 7 days.
- A statement takes every commission of the facility not on an earlier statement, for invoices issued up to its last day, so none is lost or counted twice. The admin records payments against it (partly paid, paid, overdue). The owner sees the terms and statements. An invoice voided after its statement keeps its commission on that statement.
