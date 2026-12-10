# Security review – Phase 1

Date: 2026-12-10. Scope: accounts, OTP/JWT/2FA, facilities, staff, patients, audit, web session layer.

## Controls in place (with tests)

| Area | Control |
|---|---|
| Access control | Every facility endpoint checks an active membership in *that* facility on the server, per HTTP method. Object ids from another facility return 404. A 270-case permission matrix (30 endpoints × 9 actors) runs in CI, plus a guard test that fails when a new route has no permission coverage. |
| Admin & owner accounts | Need a TOTP second factor; the server refuses owner/admin actions unless the token carries `mfa=true`. Admins and owners cannot get a session token from SMS alone. Recovery codes are hashed and single-use. |
| OTP | 6 digits, stored as HMAC, 5-minute expiry, only the newest code valid, max 5 tries per code; 3 codes per phone and 10 per IP per 10 minutes; 15-minute lockout after 5 failures (also applied to the second factor). Codes are never logged. Same response whether a phone is registered or not. |
| Sessions | 15-minute access tokens; rotating refresh tokens with blacklist; logout revokes. In the browser, tokens are only in `httpOnly`, `SameSite=Strict` cookies set by the Next.js server; JavaScript never sees them. State-changing calls also need a custom header and same-origin `Origin`. |
| Client IP | `X-Forwarded-For` is trusted only from configured proxy networks (last hop only), so per-IP limits and audit IPs can't be spoofed, and users behind the web server don't share one limit bucket. |
| Audit | Append-only `AuditLog` enforced by a PostgreSQL trigger (no UPDATE/DELETE/TRUNCATE). Logs auth events, admin decisions, staff changes, and every read/write of patient data and license files. No medical content or codes in metadata. |
| Files | License uploads: type detected from content (PDF/JPEG/PNG only), 5 MB cap, encrypted with Fernet before storage, served only through permission-checked endpoints as attachments with `nosniff` and `no-store`. |
| Encryption at rest | TOTP secrets and files encrypted with rotatable Fernet keys (`FIELD_ENCRYPTION_KEYS`). |
| Web | CSP (`default-src 'self'`, `frame-ancestors 'none'`, no external origins), plus the Phase 0 headers. |
| Secrets | None in the repo; CI generates throwaway keys; gitleaks runs on every push. |

## Accepted risks / follow-ups

1. **First 2FA enrollment trusts SMS.** Someone who controls an owner's SIM before the owner enrolls could enroll their own authenticator. Mitigation later: admin-assisted reset flow and SMS alert on enrollment (Phase 8).
2. **CSP allows inline scripts** (Next.js hydration). Move to nonces in Phase 8.
3. **Duplicate patients are flagged, not merged.** Merging needs the medical record model (Phase 4).
4. **SMS gateway** is a console/file provider until the owner picks a Yemeni provider.
5. **Production object storage**: S3-compatible service and its server-side encryption are chosen with hosting (SPEC §6.1). MinIO's community edition was archived in 2025, so development uses local disk.
