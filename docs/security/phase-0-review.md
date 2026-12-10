# Security review – Phase 0

Date: 2026-12-10. Scope: all code added in Phase 0 (no user data, auth or medical data exists yet).

## Checked and in place

| Area | Result |
|---|---|
| Secrets | None in code. `SECRET_KEY`, DB and Redis URLs are required env vars (startup fails without a secret key). `.env` is git-ignored; `.env.example` holds placeholders only. CI runs gitleaks. |
| Debug | `DEBUG` defaults to `False`; only `dev.py` turns it on. |
| Production settings | HTTPS redirect, HSTS (1 year, preload), secure + HttpOnly cookies, `X-Frame-Options: DENY`, nosniff, same-origin referrer. `manage.py check --deploy` reports no issues. |
| API default | Every DRF endpoint requires authentication unless it opts out. Only the two health endpoints opt out. |
| API docs | OpenAPI schema and Swagger UI are admin-only outside dev (tested). |
| Health endpoint | Returns only ok/fail per dependency; exception details go to logs, not the response. |
| Logging | JSON logs with a request id. Incoming `X-Request-ID` is validated (8–64 safe characters) to prevent log injection. No request bodies are logged. |
| Web headers | nosniff, frame deny, same-origin referrer, restrictive Permissions-Policy, `X-Powered-By` removed. |
| Containers | Backend and production web images run as non-root users. Python deps installed with `--require-hashes`. Postgres and Redis are not published to the host. |
| Dependencies | `pip-audit` and `npm audit --omit=dev` report no known vulnerabilities. |

## Follow-ups (scheduled, not blocking Phase 0)

1. **Content-Security-Policy** for the web app – add in Phase 1 once auth pages and API origins are known.
2. **Django admin** – restrict to platform admins with 2FA (Phase 1), and consider a non-default path.
3. **Rate limiting** – DRF throttles plus OTP limits arrive with auth in Phase 1.
4. **Dev web container runs as root** (dev target only, for bind-mounted hot reload). Production image is non-root.
5. **TLS termination** – reverse proxy and certificates are defined with hosting (open question in SPEC.md §6).
