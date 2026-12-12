# Phase 8 – Hardening and Launch Readiness

Status: **Approved 2026-12-12 under the owner's standing approval** (SPEC §11). The defaults below are the decisions. Go-live itself stays the owner's decision.

Goal: ready for real patients in Taiz.

Done when: all checklists pass and the owner approves the go-live.

The owner asked (2026-12-12) to build without payment providers and add them later. Hosting, the SMS gateway and wallets are still open (SPEC §6), so everything here works on any Linux server, in Yemen or abroad, and every provider is configuration.

## 1. Key design decisions

1. **Security review.** Go over all phases again against the OWASP Top 10 (2021) and the OWASP ASVS level 2 areas that apply, with automated scans added to CI: `bandit` for Python, `semgrep` default rules, and an OWASP ZAP baseline scan of the running web app in the end-to-end job. Every finding is fixed or listed with a reason in `docs/security/phase-8-review.md`. A checklist for an external penetration tester (scope, test accounts, roles, what to try first) goes in `docs/security/pentest-checklist.md`.
2. **Production stack.** `docker-compose.prod.yml` with Caddy in front (automatic TLS from Let's Encrypt, HTTP/2, gzip and zstd, security headers), the backend under uvicorn with several workers, Celery worker and beat, the Next.js standalone build, PostgreSQL 16 and Redis with passwords and no public ports. Images run as non-root, read-only where possible.
3. **Encrypted daily backups.** A `backup` service runs every night: `pg_dump` (custom format) plus the uploaded files, compressed and encrypted with `age` to a public key (the server can write backups but cannot read them; the private key is kept offline by the owner). Copies go to local disk and, when configured, any S3-compatible bucket. Keeps 14 daily and 8 weekly copies. A restore script and a CI job prove a backup restores into an empty database with the same row counts. A monthly restore drill is in the runbook.
4. **Monitoring and alerts.**
   - Error tracking: Sentry SDK in backend, web and app, switched on by a DSN in the environment (works with sentry.io or self-hosted GlitchTip). Medical data is scrubbed before sending: no request bodies, no cookies, no query strings, user id only.
   - Health: the existing `/api/health/` gains checks for the Celery worker and beat (heartbeat keys written every minute) and the backup age (last backup older than 26 hours is unhealthy).
   - Uptime alerts: an Uptime Kuma service in the production stack checks the site, the API health and the beat heartbeat and alerts by Telegram, e-mail or SMS. An external free monitor is suggested in the guide too, since a monitor on the same server cannot report the server being down.
   - Metrics: request counts and latency per endpoint group in the logs (JSON), enough for the pilot.
5. **Terms, privacy and consent screens.** Arabic terms of use and privacy policy pages on the web (`/terms`, `/privacy`) and in the app, versioned. On first sign-in, and when the version changes, the user must accept them before using the platform; the acceptance (version and time) is stored and audited. A separate, plain-language consent screen explains the medical record sharing rules before a patient first opens their record. The texts are drafts by Claude and must be reviewed by a Yemeni lawyer before the launch (listed in the go-live checklist).
6. **Load testing.** Locust scenarios for the pilot load (search, doctor profile and slots, booking, live queue polling, receptionist desk sync, record reads) against the production stack on one server. Target for the pilot: 200 concurrent users with p95 under 800 ms and no errors. Results and the server size used go in `docs/ops/load-test.md`. A short smoke run is added to CI to catch regressions.
7. **Documentation.** `docs/ops/deployment.md` (server requirements, DNS, first deploy, environment variables, updates, rollback), `docs/ops/runbook.md` (daily checks, alerts and what to do, restore, rotating secrets and keys, incident response, data requests), `docs/ops/providers.md` (adding an SMS gateway, a wallet, storage, push), and `docs/go-live-checklist.md`.
8. **Open items carried from earlier phases.**
   - Controlled medicines (Phase 6 review): a "controlled" flag on drugs; such prescriptions are dispensed in one go only, and the pharmacist confirms the ID was checked.
   - App lab result lines: keep value and unit left-to-right inside Arabic text.

## 2. API additions

| Area | Endpoints |
|---|---|
| Legal | `legal/` (current versions, public), `me/terms/` (accept the current version) |
| Health | `health/` gains `worker`, `beat` and `backup` checks |

`GET me/` gains `terms_version_accepted` and `terms_current`.

## 3. Tests

- Terms: a user who has not accepted is sent to the terms screen (web and app); accepting records version and time; a new version asks again.
- Health: worker, beat and backup checks report unhealthy when stale.
- Backups: CI creates a backup, encrypts it, restores it into an empty database and compares row counts; a backup without the key cannot be read.
- Controlled medicines: partial dispense refused, ID check required.
- Sentry scrubbing: an event never contains request data, cookies or medical fields.
- Load: Locust smoke run in CI.

## 4. Steps

1. Plan (this file) and SPEC §14.
2. Security scans in CI and the review; fixes.
3. Terms, privacy and consent screens (backend, web, app).
4. Monitoring: Sentry, health checks, heartbeats.
5. Production stack, backups and restore test.
6. Load tests.
7. Controlled medicines and the app polish item.
8. Deployment guide, runbook, providers guide, pentest checklist, go-live checklist; README and CHANGELOG; PR, CI green, merge, Arabic summary.

## 5. Defaults (decisions)

- Caddy for TLS; any Linux server with Docker; 4 vCPU, 8 GB RAM, 100 GB SSD suggested for the pilot.
- `age` for backup encryption; 14 daily and 8 weekly copies.
- Sentry-compatible error tracking, off until a DSN is set.
- Uptime Kuma in the stack plus one external monitor.
- Terms and privacy as drafts for legal review.

## 6. Needs the owner before go-live

- Hosting choice and a domain name.
- SMS gateway account; wallet providers when ready (not needed for launch).
- Legal review of the terms and privacy texts.
- Who receives alerts, and who keeps the backup private key.
