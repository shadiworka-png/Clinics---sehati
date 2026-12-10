# Phase 0 – Foundation (plan, awaiting approval)

Status: **Draft – not approved. No code is written until the owner approves this plan.**

Goal: a running skeleton that every later phase builds on.
Done when: `docker compose up` runs everything, CI passes, and an Arabic RTL home page loads.

> Note: `docs/SPEC.md` is not in the repository yet. This plan is based on the build brief only and will be re-checked against the spec once it is added.

## 1. Repository layout

```
backend/     Django + DRF project (Python 3.12)
web/         Next.js (TypeScript) dashboards, Arabic RTL
mobile/      placeholder README only (Flutter starts in Phase 3)
docs/        SPEC.md, plans/, CHANGELOG.md, architecture notes
infra/       docker/, compose overrides, nginx (later), CI helpers
.github/     workflows/ci.yml
docker-compose.yml, .env.example, README.md, .editorconfig, .gitignore
```

## 2. Tasks (each one is a small step with its own commit)

1. **Repo scaffolding** – folders above, `.gitignore`, `.editorconfig`, `README.md`, `docs/CHANGELOG.md`, `.env.example`.
2. **Backend skeleton**
   - Django 5.2 LTS + DRF, project package `config/` with split settings: `base.py`, `dev.py`, `test.py`, `prod.py`; all secrets and hosts from environment variables (`django-environ`).
   - `apps/` folder for domain apps; one starter app `core` (health check, shared utilities).
   - PostgreSQL connection, Redis cache, Celery app wired with one sample task.
   - OpenAPI docs via `drf-spectacular` (`/api/schema/`, `/api/docs/`).
   - Structured JSON logging with request id; no medical data in logs.
   - Secure defaults in `prod.py`: HTTPS redirect, HSTS, secure cookies, strict CORS, `DEBUG=False`.
   - Response compression (GZip middleware) and default pagination set up now.
   - Tooling: ruff, black, mypy + django-stubs, pytest + pytest-django.
3. **Health-check endpoint** – `GET /api/health/` returns status of app, database, Redis; `GET /api/health/live/` for a cheap liveness probe. Tests for both.
4. **Web skeleton**
   - Next.js (App Router, TypeScript strict), `<html lang="ar" dir="rtl">`.
   - i18n with `next-intl`, Arabic as the only locale; all strings in `messages/ar.json`, none hard-coded.
   - Arabic font self-hosted (proposal: IBM Plex Sans Arabic, or another you prefer) so it works without Google Fonts access.
   - Base design system: colour and spacing tokens, RTL-safe logical CSS (Tailwind with logical properties), Button, Input, Card, Icon+Label, Page layout. Small-screen first.
   - Arabic RTL home page that calls `/api/health/` and shows system status.
   - ESLint, Prettier, `tsc --noEmit`, Playwright smoke test (page loads, `dir="rtl"`, Arabic title visible).
5. **Docker Compose** – services: `db` (PostgreSQL 16), `redis`, `backend` (Django dev server / gunicorn), `worker` (Celery), `web` (Next.js). Health checks and `depends_on` so `docker compose up` starts cleanly. Optional `minio` service (see question 5).
6. **CI (GitHub Actions)** – on every push and PR:
   - Backend: ruff, black --check, mypy, pytest (with a PostgreSQL and Redis service), `pip-audit`.
   - Web: eslint, tsc, build, Playwright smoke test, `npm audit --audit-level=high`.
   - Repository: secret scanning with `gitleaks`.
7. **Wrap-up** – run all tests, security review of the new code, update `README.md` (how to run) and `docs/CHANGELOG.md`, summary to owner.

## 3. Data models

None in Phase 0 (models start in Phase 1). Only Django's built-in tables.

## 4. Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/api/health/` | none | app + DB + Redis status |
| GET | `/api/health/live/` | none | liveness probe |
| GET | `/api/schema/`, `/api/docs/` | none in dev, admin-only in prod | OpenAPI |

## 5. Screens

- Arabic RTL home page (placeholder landing + system status).

## 6. Tests

- Backend: health endpoints (healthy and DB-down cases), settings load for each environment, Celery sample task runs eagerly in test.
- Web: Playwright smoke test for RTL home page; component render tests are optional in this phase.
- CI must be green before the phase is marked done.

## 7. Open questions

See the list sent to the owner in the project thread; answers will be recorded here.
