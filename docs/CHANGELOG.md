# Changelog

All notable changes to Sehati are recorded here, by phase.

## [Unreleased] – Phase 1: Accounts, roles and facilities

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
