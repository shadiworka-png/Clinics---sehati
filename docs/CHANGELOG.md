# Changelog

All notable changes to Sehati are recorded here, by phase.

## [Unreleased] – Phase 0: Foundation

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
