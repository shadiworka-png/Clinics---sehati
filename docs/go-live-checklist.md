# Go-live checklist

Phase 8 is done when every line here is ticked and **the owner approves the go-live**. Lines marked "owner" need the owner's accounts, money or decisions; the rest is ready in the code.

## A. Decisions and accounts (owner)

- [ ] Hosting chosen (in Yemen or abroad) and a server of at least 4 vCPU / 8 GB / 100 GB SSD
- [ ] Domain name registered, pointing at the server
- [ ] SMS gateway account with an Arabic sender name, tested on all Yemeni networks (`docs/ops/providers.md`)
- [ ] Firebase service-account key placed on the server (push)
- [ ] Error tracking project (sentry.io or GlitchTip), optional but recommended
- [ ] Off-site backup bucket, optional but recommended
- [ ] Who receives alerts (Telegram group or phones) and who is on call
- [ ] Who keeps the backup private key and the encryption keys offline (two copies, two places)
- [ ] Terms of use and privacy policy reviewed by a Yemeni lawyer; texts updated in `backend/apps/accounts/legal.py` and the version raised in settings if they change
- [ ] Pilot facilities in Taiz agreed (clinics, a lab, a pharmacy), with their licenses ready to upload

## B. Built and tested (done in Phases 0–8)

- [x] All automated tests pass in CI: backend (about 2,000 tests including the permission matrix of every route × 9 roles), web end-to-end flows of Phases 1–8, app unit tests and the Android emulator flow
- [x] Security review of all phases (`docs/security/phase-0-review.md` … `phase-8-review.md`); static analysis (semgrep, ruff security rules), secret scan, dependency audits and an OWASP ZAP baseline scan run in CI
- [x] Encrypted nightly backups; restore proven in CI on every change (`infra/backup/test-restore.sh`)
- [x] Load test: 200 concurrent users, 0 errors, p95 68 ms (`docs/ops/load-test.md`)
- [x] Health checks for the database, cache, scheduler and backup age; uptime monitor in the stack
- [x] Error tracking that never sends medical or personal data
- [x] Arabic terms, privacy policy and record-sharing consent screens on web and app, with stored, audited acceptance
- [x] Deployment guide, runbook and providers guide (`docs/ops/`)

## C. Staging rehearsal (before real patients)

- [ ] Staging server deployed with `docs/ops/deployment.md`, on its own domain
- [ ] External penetration test on staging (`docs/security/pentest-checklist.md`); critical and high findings fixed and retested
- [ ] Load test repeated on the real server size (`docs/ops/load-test.md`), p95 under 800 ms
- [ ] Restore drill done once by the person who will do it in an emergency (runbook)
- [ ] One full day of the pilot rehearsed with facility staff: register, book, queue, visit, lab, prescription, dispense, invoice

## D. Production day

- [ ] Production deployed from a tagged release; `.env.prod` complete; `PAYMENT_MOCK_CONFIRM=false`
- [ ] No demo data in production (`seed_demo` refuses to run with `DEBUG` off)
- [ ] Platform admin created and second factor set up
- [ ] First backup taken and `/api/health/` all `ok`
- [ ] Uptime alerts tested (stop the web container for two minutes and confirm the alert arrives)
- [ ] Release APK built with the production address and published; `APP_MIN_VERSION` set
- [ ] Pilot facilities registered, licenses reviewed and approved

## E. Owner approval

- [ ] **The owner approves the go-live** (date and name):
