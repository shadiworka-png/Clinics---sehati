# Changelog

All notable changes to Sehati are recorded here, by phase.

## Mobile store readiness (2026-12-12)

### Added
- Android build flavors: `google` (Google Play, Firebase push) and `huawei` (Huawei AppGallery, Huawei Push Kit in native code of that flavor only; CI checks the Google build has no Huawei code).
- Backend Huawei Push Kit provider (`apps.notifications.hms.HMSPushProvider`); each device is pushed through its own platform's provider; FCM messages carry an APNs block for iPhones.
- iOS project (`mobile/ios`, bundle id `ye.sehati.patient`, iPhone only, Arabic, push entitlement, Face ID text); unsigned iOS build on macOS in CI when iOS files change.
- Manual "Mobile store release" workflow: signed Google Play AAB, AppGallery AAB and APK, and an iPhone build signed in the cloud and uploaded to App Store Connect, all from repository secrets.
- In-app account deletion (حسابي → حذف حسابي) and the public page `/delete-account`, as Apple and Google require; staff finish deletions from the Django admin (`docs/ops/account-deletion.md`).
- Store reviewers' demo login (`STORE_REVIEW_PHONE`/`STORE_REVIEW_CODE`, patient accounts only, off by default).
- App icon (replacing the Flutter default), store graphics, Arabic store texts and privacy answers (`docs/stores/`), HarmonyOS assessment.

### Fixed
- The load test asked for "today's" slots in UTC, which is yesterday in Yemen after 21:00 UTC.

## Phase 8: Hardening and go-live readiness (built under the owner's standing approval, 2026-12-12)

### Added
- Security: semgrep (pinned rules) and an OWASP ZAP baseline scan in CI; full Phase 8 security review in `docs/security/phase-8-review.md`; checklist for the external penetration test in `docs/security/pentest-checklist.md`.
- Terms of use, privacy policy and medical-record consent in Arabic (`GET legal/`), with versioned acceptance stored and audited per user; web pages `/terms` and `/privacy`, a terms gate and a record-consent explainer on web and in the app.
- Monitoring: Sentry error tracking with a scrubber that removes health data, phone numbers, tokens and query strings; health check now covers the scheduler (Celery beat heartbeat) and the last backup; Uptime Kuma in the production stack.
- Production stack (`docker-compose.prod.yml`): Caddy with automatic HTTPS and security headers, read-only backend containers, Redis with a password, a migrate step, and a backup service.
- Encrypted daily backups (pg_dump + age, daily and weekly retention, optional off-site copy with rclone) with a restore script; CI restores a real encrypted backup on every run.
- Load testing with Locust (`loadtest/`) and a CI smoke run; 200 users for 5 minutes gave 0 failures and p95 of 68 ms (`docs/ops/load-test.md`).
- Controlled medicines: flagged drugs are dispensed whole only, and the pharmacist must confirm checking the patient's ID.
- Generic HTTP SMS gateway provider (`HttpSMSProvider`), configured by environment variables only.
- Docs: deployment guide, runbook, how to add SMS / wallet / push providers (`docs/ops/providers.md`), and the go-live checklist (`docs/go-live-checklist.md`).
- Tests: 1,983 backend tests, Playwright legal flow, 3 new app tests.

### Changed
- Database connections use a pool (`DB_POOL_MAX_SIZE`).
- App lab results show values, units and ranges left-to-right inside Arabic text.

## Phase 7: Payments, billing and reports (built under the owner's standing approval, 2026-12-12)

### Added
- Billing (`apps/billing`): invoices with lines from the facility's services or free text, drafts, then issue with a gapless number per facility and year (`{facility}-{year}-{000001}`); visit invoices start from the booked service, lab invoices from the lab's prices.
- Cash payments with receipts (`{invoice}-R{n}`), partial payments, owner-only discounts, voids (with reason, before any payment) and refunds (with reason).
- Payment provider interface for mobile wallets with a working mock wallet: the patient pays the whole balance, the wallet answers through a signed webhook (HMAC, 5-minute window, idempotent). Real wallets plug in later.
- Plans and subscriptions managed by the platform admin; the owner sees the facility's plan and when it ends.
- Reports: facility report (visits, waiting time, invoices, money by day and by cash/wallet, lab orders, prescriptions) and platform report, both downloadable as right-to-left Excel; anonymized health statistics (patients per district, month and diagnosis, groups under 5 hidden).
- Web: billing page (`/billing/{id}`: invoices, new invoice, report, subscription), "فاتورة" buttons on the desk's finished visits and the lab's orders, A5 invoice and 80 mm receipt print pages, patient "فواتيري" with the mock wallet, admin "الباقات والتقارير".
- App: "فواتيري" in the account tab, behind the app lock, with wallet payment; invoice notifications open it.
- Tests: 1,931 backend tests (permission matrix extended with every billing route × 9 roles, a numbering race test), a full Playwright billing flow, 4 new app tests and an extended emulator flow.
- `seed_demo`: three plans, an active subscription for "مجمع الأمل الطبي", and two invoices for the demo patient (one paid, one waiting).
- Phase 7 security review in `docs/security/phase-7-review.md`.

### Changed
- Admin facility list accepts `?q=` to find a facility by name.
- New settings: `PAYMENT_WEBHOOK_SECRET`, `PAYMENT_MOCK_CONFIRM` (see `.env.example`).

## Phase 6: E-prescriptions and pharmacies (built under the owner's standing approval, 2026-12-12)

### Added
- Pharmacy (`apps/pharmacy`): drug catalog with a starter list of 137 common medicines (WHO essential medicines; generic and Arabic names, form, strength, common trade names in English and Arabic), admin-editable; spelling-tolerant search, also by trade name ("بنادول").
- Stock: each pharmacy marks medicines as available, limited or unavailable, by hand or by downloading its Excel sheet, filling it and uploading it back (bad rows are listed by row number).
- Prescriptions: a doctor prescribes for a patient seen today (dose, frequency, duration, quantity, instructions, note), from scratch or from a saved template; the patient gets an 8-character code by SMS and push; valid 30 days (daily expiry task); the doctor can cancel while something is still due.
- Dispensing: the pharmacist finds the prescription by code and the last 4 digits of the phone, then hands over all or part of it; the rest can be given later at the same or another pharmacy. Never more than is due, never twice (row locks, tested with two pharmacists at once).
- Patient: "الوصفات" tab with the code, what was dispensed where, and pharmacies that report having the medicines (most complete first, with when they last updated).
- Record: prescriptions appear in the patient's record and the doctor's view; every prescription read and change is in "who viewed my record".
- Web: pharmacy dashboard (`/pharmacy/{id}`: dispense, stock, history), prescription form with templates on the doctor's visit screen, patient tab.
- App: "الوصفات" tab behind the app lock with the code and pharmacies with stock; prescription notifications open it.
- Tests: 1,653 backend tests (permission matrix extended with every pharmacy route × 9 roles), a full Playwright pharmacy flow, 3 new app widget tests and an extended emulator flow.
- `seed_demo`: two approved pharmacies ("صيدلية الشفاء", "صيدلية ابن سينا") with stock, pharmacist `700000041`, and an open prescription (code `RXDEMO35`) for the demo patient.
- Phase 6 security review in `docs/security/phase-6-review.md`.

### Changed
- `GET me/record/` and the doctor's record include `prescriptions`.
- The app's record screen has a sixth tab.
- CI end-to-end job: `THROTTLE_ANON` raised for the test run, like `THROTTLE_AUTH`.

## Phase 5: Labs and test results (built under the owner's standing approval, 2026-12-12)

### Added
- Labs (`apps/labs`): test catalog with a starter list of 82 common tests (Arabic names, sample, unit, adult reference ranges), admin-editable; spelling-tolerant search.
- Lab prices: each lab lists the tests it performs, the price in YER, the expected time and availability (owner or lab staff).
- Orders: a doctor orders tests for a patient seen today (with a note and priority); the patient gets an 8-character order code by SMS and push.
- Choosing a lab: the patient sees labs that perform every test, cheapest first, and picks one; or gives the code and the last 4 digits of the phone at any lab counter.
- Lab workflow: received → sample taken → in progress → ready, one step at a time with full history. Results as numbers (low/high flags), text, or a PDF/image report that becomes part of the record. Release needs every result or a report. Corrections after release need a reason and keep the old values. Cancelling is possible before the sample; orders expire after 30 days (daily task).
- Notifications: SMS and push to the patient (or family account) when results are ready or corrected; push to the doctor, plus a "نتائج تحاليل جاهزة" list on the doctor's clinic page.
- Record: lab orders appear in the patient's record and in the doctor's view (other doctors follow the Phase 4 consent rules). Every lab read and change is in "who viewed my record".
- Web: lab dashboard (`/lab/{id}`: receive by code, work list, results, report, release, corrections, prices), order form on the doctor's visit screen, "التحاليل" tab in "سجلي الطبي".
- App: "التحاليل" tab behind the app lock with the order code, lab choice, cancel and flagged results; lab notifications open it.
- Tests: 1,392 backend tests (permission matrix extended with every lab route × 9 roles), a full Playwright lab flow, 5 new app widget tests and an extended emulator flow.
- `seed_demo`: two approved labs ("مختبر النور الطبي", "مختبرات البرج") with fake prices, lab staff `700000040`, and a finished result for the demo patient.
- Phase 5 security review in `docs/security/phase-5-review.md`.

### Changed
- `GET me/record/` and the doctor's record include `lab_orders`.
- The app's record screen has a fifth tab; the tab index in `/record?tab=` is clamped.

## Phase 4: Unified medical record and consent (approved 2026-12-12)

### Added
- Medical record (`apps/records`): medical profile, visits with ICD-10 diagnoses, addenda, versions of every edit, encrypted attachments, visit templates. All free text is encrypted.
- ICD-10 starter list of 451 common conditions with Arabic labels, spelling-tolerant search in Arabic, English or by code; admins add and edit codes.
- Consent: the patient grants a whole facility or one doctor, until revoked or for 24 hours, and revokes at any time. At the clinic the doctor asks and the patient gets an SMS code (and an in-app request they can accept).
- Emergency access: 24 hours, read-only, with a written reason, SMS to the patient, admin review, and "not justified" outcomes shown to the facility owner.
- Patient API and pages: whole record, own uploads, consents, pending requests and "who viewed my record", also for family members.
- Web: doctor's "today" list and visit screen (allergies first, history by access level, consent by SMS code, emergency button, visit form with templates and ICD-10 search, files), patient "سجلي الطبي", admin emergency review, owner "الدخول الطارئ" tab.
- App: "سجلي الطبي" with profile, visits, files list, consents, requests and access log; 4-digit PIN plus fingerprint lock; screenshots blocked on medical screens; consent and emergency notifications open the record.
- Tests: 1,063 backend tests in total (the permission matrix covers every route × 9 roles), a full Playwright flow across two clinics, 13 new app widget tests and an extended emulator flow.
- `seed_demo`: a second clinic ("مستوصف السلام", doctor `700000024` on duty all day) and a short fake history for the demo patient.
- Phase 4 security review in `docs/security/phase-4-review.md`.

### Changed
- `GET /api/v1/me/facilities/` includes `doctor_id` for the caller's doctor role.
- New setting `OTP_REQUESTS_PER_IP` (default 10).
- Android: `MainActivity` is a `FlutterFragmentActivity` (needed by the fingerprint prompt) and the launch themes are AppCompat.

## Phase 3: Patient mobile app (approved 2026-12-11)

### Added
- Flutter patient app for Android 8.0+ (`mobile/`), Arabic RTL only, IBM Plex Sans Arabic, colors from the web design. App name "صحتي", id `ye.sehati.patient`.
- SMS code sign-in with automatic token refresh; staff accounts are sent to the web dashboard.
- Doctor and clinic search, profiles, working hours and services, with an offline cache (marked as saved data when stale).
- Booking a time or joining today's queue, for yourself or a family member; my appointments (upcoming/past) and cancellation. A dropped connection never causes a double booking.
- Live queue page over WebSocket with ETag polling fallback; vibration when called; "next appointment" card on the home screen.
- Push notifications through Firebase Cloud Messaging (HTTP v1) with SMS fallback; tapping a notification opens the live page; notifications can be turned off in the app.
- Account tab: own patient profile, family members (add/edit), notifications switch, logout, app version and support phone.
- Forced-update screen driven by `GET /api/v1/app/config/` (`APP_MIN_VERSION`, `APP_LATEST_VERSION`, `APP_DOWNLOAD_URL`, `SUPPORT_PHONE`).
- CI: analyze, format, 70 widget/unit tests, APK size gate (< 20 MB per APK, about 9 MB today), and the full patient flow on an Android 8.0 emulator against a real backend, with screenshots. The job asks for 1 GB RAM, but the Android emulator raises 64-bit images to at least 1.5 GB (Flutter no longer supports 32-bit x86 images).
- Phase 3 security review in `docs/security/phase-3-review.md`.

### Changed
- Push is sent to every device of the account (not only the first), and installation ids that Firebase reports as gone are removed.
- New settings: `FCM_PROJECT_ID`, `FCM_CREDENTIALS_JSON` / `FCM_CREDENTIALS_FILE`, `APP_MIN_VERSION`, `APP_LATEST_VERSION`, `APP_DOWNLOAD_URL`, `SUPPORT_PHONE`.

## Phase 2: Booking and live queues (approved 2026-12-11)

### Added
- Public Arabic search for doctors and clinics (spelling-tolerant, by specialty, district, "available today"), doctor and clinic profiles.
- Booking rules per facility (booking window, cancellation cut-off, grace period, no-show blocking, remote queue on/off), editable by the owner.
- Scheduled appointments from working hours and service length, and "join today's queue" from home; booking for family members; cancellation with cut-off.
- Live queue per doctor per day: numbers, check-in, call next (double-tap safe), start, done, no-show, pause/close; ordering by appointment time with a grace period.
- Patient live position with estimated wait range, over WebSocket (Django Channels, one-time tickets) with polling fallback.
- Notifications: booking confirmation for desk/phone/WhatsApp bookings, reminder 3 hours before, "3 patients ahead", "your turn", facility cancellation; push first, SMS fallback; Celery beat for reminders and closing past days.
- Front-desk screen (installable PWA) that keeps working offline and syncs when the connection returns; walk-ins by desk, phone or WhatsApp.
- Owner "today" dashboard and booking-rules tab.
- `seed_demo`: an on-duty emergency doctor, a demo patient with a child, and walk-ins in today's queue.
- Tests: 615 backend tests (permission matrix extended, concurrency and offline-sync tests); Playwright flow for a full day including offline work.
- Phase 2 security review in `docs/security/phase-2-review.md`.

### Changed
- The backend now runs as ASGI: uvicorn in development, gunicorn with uvicorn workers in production. A `beat` service was added to Docker Compose.
- New settings: `PUSH_PROVIDER`, `REMINDER_HOURS_BEFORE`, `CHANNELS_REDIS_URL` (optional).

## Phase 1: Accounts, roles and facilities (approved 2026-12-11)

### Added
- Phone-number users (+967), SMS OTP login and sign-up, JWT sessions with rotation and logout.
- TOTP two-factor authentication with recovery codes for platform admins and facility owners.
- OTP and 2FA rate limits and lockout; trusted-proxy client IP resolution.
- Append-only audit log (database trigger) for auth, admin, staff and patient-data events.
- Arabic text normalization; Taiz districts (23) and 32 Arabic specialties seeded.
- Facilities: registration, encrypted license uploads, admin approve / reject / request info with SMS notice, resubmission.
- Staff: add receptionists, doctors, lab staff, pharmacists by phone; doctor profiles, specialties, weekly hours; services with prices in YER.
- Patients: own profile, family dependents, front-desk registration of walk-in/phone patients, possible-duplicate detection and admin review.
- Admin: pending facilities, users (search, deactivate), stats, duplicates.
- Web: Arabic RTL login with 2FA enrollment (QR), dashboards for owners, staff and admins, httpOnly-cookie session proxy, CSP.
- Tests: 389 backend tests incl. a 270-case permission matrix; Playwright end-to-end flow (owner → admin → staff) in CI.
- `create_platform_admin` and `seed_demo` management commands.

### Changed
- **Development databases must be reset** (`docker compose down -v`): the custom user model replaces Django's default.
- Development file storage uses local disk; production uses S3-compatible storage via `S3_*` settings.

## Phase 0: Foundation (approved 2026-12-10)

### Added
- `docs/SPEC.md` system specification written from the owner's build brief, with decisions and open questions.
- `docs/plans/phase-0.md` foundation plan.
- Monorepo layout: `backend/`, `web/`, `mobile/`, `docs/`, `infra/`.
- Backend: Django 5.2 LTS + DRF, dev/test/prod settings from environment variables, PostgreSQL, Redis cache, Celery worker, OpenAPI docs, gzip, default pagination, JSON logging with request id.
- Health endpoints: `GET /api/health/` (database + cache) and `GET /api/health/live/`.
- Web: Next.js 16 + TypeScript, Arabic-only i18n (next-intl), RTL layout, self-hosted IBM Plex Sans Arabic, Tailwind design tokens, base components (Button, Card, Icon, IconLabel, StatusBadge), Arabic home page with live system status.
- Docker Compose for db, redis, backend, worker and web; production Dockerfiles (non-root).
- GitHub Actions CI: ruff, black, mypy, pytest with coverage, migration check, pip-audit; eslint, prettier, tsc, build, Playwright (desktop + small Android), npm audit; Docker image builds; gitleaks.
- Phase 0 security review in `docs/security/phase-0-review.md`.
