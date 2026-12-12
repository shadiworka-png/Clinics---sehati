# Security review – Phase 8 (whole platform)

Date: 2026-12-12. Scope: everything built in Phases 0–8 (backend, web, patient app, production stack), reviewed again against the OWASP Top 10 (2021) and the OWASP ASVS level 2 areas that apply, plus the Phase 8 additions: legal acceptance, error tracking, health checks, production stack, backups, load test, controlled medicines and the SMS gateway provider. Each earlier phase has its own review (`phase-0-review.md` … `phase-7-review.md`).

## Automated checks (all in CI, on every push)

| Check | Tool | Result |
|---|---|---|
| Python security lint | ruff `S` rules (the bandit rule set) | clean; every `noqa: S…` has a reason next to it |
| Static analysis | semgrep community rules (pinned) for Python, TypeScript, JavaScript and Dockerfiles; fails on ERROR | 0 findings |
| Passive web scan | OWASP ZAP baseline against the running web app; missing clickjacking, nosniff or CSP headers and `X-Powered-By` leaks fail the build (`web/zap-rules.tsv`) | runs after the e2e suite |
| Secrets | gitleaks | clean |
| Dependencies | pip-audit, npm audit (high and above) | no known vulnerabilities |
| Types | mypy (strict), tsc, flutter analyze | clean |
| Access control | permission matrix: every API route × 9 roles, plus "every route is in the matrix" | passes (about 2,000 backend tests) |
| Backups | back up, refuse a wrong key, restore into an empty database, compare every table's row count | passes |
| Load | 30-user smoke run; no errors, p95 under 800 ms | passes |

## OWASP Top 10 (2021)

| Risk | Where it stands |
|---|---|
| A01 Broken access control | Every permission is decided in Django (`apps/access`), never in the web or app. Facility data is reachable only through memberships of approved facilities; medical records only during an active visit, with the patient's SMS consent, or by audited emergency access. The matrix test covers every route and role. Object ids from another facility return 404 (tested). |
| A02 Cryptographic failures | TLS everywhere (Caddy, HSTS preload). Sensitive fields and every uploaded file are encrypted with rotating Fernet keys. OTP codes, recovery codes and TOTP secrets are hashed or encrypted. Backups are encrypted to an offline `age` key: the server cannot read its own backups. |
| A03 Injection | ORM only (no raw SQL with user input); React escapes output; Excel exports neutralise formulas; the SMS gateway fills a fixed field template and URL-encodes values. |
| A04 Insecure design | Threats reviewed per phase. Rate limits on sign-in and OTP (per phone and per IP), lockouts, idempotent payment completion, row locks for numbering, dispensing and payments (race tests). |
| A05 Security misconfiguration | Production settings force secure cookies, HSTS, nosniff, frame denial; DEBUG off; demo commands refuse to run without DEBUG; the API schema is staff only; the Django admin is not published; containers are non-root and read-only with `no-new-privileges`; the database and Redis have passwords and no public ports. |
| A06 Vulnerable components | Hash-pinned Python requirements, lockfiles for npm and pub, audits in CI. |
| A07 Identification and authentication | Phone + SMS code; JWT with short access tokens and rotating, blacklisted refresh tokens; TOTP second factor required for admins and facility owners, with recovery codes; app lock with PIN or biometrics on medical screens. |
| A08 Software and data integrity | Signed payment webhooks (HMAC, timestamp window, constant-time compare); CI on every change; no unsigned code downloads at runtime. |
| A09 Logging and monitoring | Audit log of every medical read and every sensitive change; JSON logs with request ids; error tracking with medical data scrubbed; health checks for database, cache, scheduler and backup age; uptime alerts. |
| A10 SSRF | The server only calls fixed, configured HTTPS endpoints (Firebase, the SMS gateway, wallets); no user-supplied URLs are fetched. |

## Phase 8 findings and fixes

| # | Finding | Status |
|---|---|---|
| 1 | **Database connections ran out under load.** Under ASGI each request thread kept its own persistent connection; at 200 users PostgreSQL refused new ones and requests failed with 500 (availability). | Fixed: a bounded connection pool per process (`DB_POOL_MAX_SIZE`); 200-user rerun with 0 errors, p95 68 ms. |
| 2 | **Workers would not start in production.** Celery's Redis transport needs `packaging`, which only the development tools installed; the dev stack hid it. Found by running the production stack. | Fixed: declared as a dependency; the production stack was started and checked end to end. |
| 3 | **Internal API calls were redirected to HTTPS.** With `SECURE_SSL_REDIRECT` on behind Caddy, the web server's calls to the API on the private network were redirected and failed. | Fixed: Caddy redirects visitors; Django does not redirect inside the private network (health probes also exempt). |
| 4 | The Django admin site was routed publicly (staff only, but an extra login surface). | Fixed: not published by Caddy. |
| 5 | Error reports could carry request bodies, headers, local variables or log arguments. | Fixed: nothing personal is collected (`data_collection` off) and `scrub_event` keeps only the error, stack without variables, path with ids masked and user id (tested with a report full of medical data). |
| 6 | Controlled medicines (tramadol and similar) could be dispensed in parts at several pharmacies (Phase 6 open item). | Fixed: whole quantity in one hand-over, ID check required and audited. |
| 7 | Patients had no terms, privacy policy or explanation of record sharing. | Fixed: versioned Arabic texts, acceptance stored with version and time and audited; drafts for legal review. |
| 8 | Sign-in codes could leak through gateway error messages. | Prevented: `HttpSMSProvider` errors carry the masked phone only, never the message; https only (tested). |

## Accepted risks and follow-ups

1. **Rate limits are per IP.** Many Yemeni mobile users share a public address (carrier-grade NAT), so busy networks may hit the anonymous limit. Kept for the pilot; the runbook says how to watch and raise it.
2. **Terms acceptance is enforced by the web and the app, not by every API call.** Acceptance is recorded at sign-in for every client we ship, and a new version blocks both clients until accepted. A custom API client could skip the gate; there are no third-party clients.
3. **Error tracking covers the backend only.** Browser and app crashes are not reported yet; the backend sees every failing API call. Adding the Sentry SDK to web and app is a follow-up (same scrubbing rules).
4. **Docker base images are pinned by tag, not by digest.** Updates are pulled deliberately (runbook, weekly); pinning by digest with automated update PRs is a follow-up.
5. **No external penetration test yet.** The checklist for the tester is ready (`pentest-checklist.md`); the test is part of the go-live checklist.
6. **Single server.** One machine runs everything; a hardware failure means restoring from the nightly backup (up to 24 hours of data). Acceptable for the pilot; a standby database is the next step after it.
7. **Legal texts are drafts** written without a lawyer; they must be reviewed before launch (go-live checklist).
8. Earlier open items not covered above are unchanged (see the Phase 7 review).
