# Sehati – منصة صحتي الموحدة

Digital health platform for Yemen (pilot: Taiz). Connects patients, clinics, labs and pharmacies around a consent-based unified medical record. Arabic, right-to-left UI.

- Specification: [`docs/SPEC.md`](docs/SPEC.md) (source of truth)
- Phase plans: [`docs/plans/`](docs/plans/)
- Changes: [`docs/CHANGELOG.md`](docs/CHANGELOG.md)

**Status:** Phase 0 (foundation) complete, awaiting owner approval.

## Repository layout

| Path | What |
|---|---|
| `backend/` | Django 5.2 + Django REST Framework API (Python 3.12), Celery worker |
| `web/` | Next.js (TypeScript) dashboards, Arabic RTL, next-intl, Tailwind |
| `mobile/` | Flutter patient app (from Phase 3) |
| `infra/` | Dockerfiles and deployment files |
| `docs/` | Spec, plans, changelog, security reviews |

## Run everything with Docker

Requirements: Docker with Compose v2.

```bash
cp .env.example .env        # then replace every CHANGE_ME value
docker compose up --build
```

| Service | URL |
|---|---|
| Web (Arabic home page) | http://localhost:3000 |
| API health | http://localhost:8000/api/health/ |
| API docs (dev only) | http://localhost:8000/api/docs/ |

The home page shows a "حالة النظام" (system status) card that turns green when the API, database and Redis are healthy. Migrations run automatically when the backend starts.

## Run without Docker

Backend (needs PostgreSQL and Redis running locally):

```bash
cd backend
uv sync
export DJANGO_SECRET_KEY=dev-only DATABASE_URL=postgres://sehati:sehati@localhost/sehati REDIS_URL=redis://localhost:6379/0
uv run python manage.py migrate
uv run python manage.py runserver
uv run celery -A config worker -l INFO   # in another terminal
```

Web:

```bash
cd web
npm ci
API_INTERNAL_URL=http://localhost:8000 npm run dev
```

## Checks (same as CI)

```bash
# backend
cd backend
uv run ruff check . && uv run black --check . && uv run mypy . && uv run pytest
uv run pip-audit --strict -r requirements.txt

# web
cd web
npm run lint && npm run format:check && npm run typecheck && npm run build && npm run test:e2e
```

After changing Python dependencies, regenerate the Docker requirement files:

```bash
cd backend
uv export --frozen --no-dev --no-emit-project -o requirements.txt
uv export --frozen --only-dev --no-emit-project -o requirements-dev.txt
```

## Conventions

- All UI text is Arabic and lives in `web/messages/ar.json`; never hard-code strings in components.
- Use logical CSS (`ms-`, `pe-`, `start`, `end`), never `left`/`right`.
- Code, comments, commits and docs are in English.
- Never commit secrets or real patient data. Seed data uses fake Arabic names and phone numbers.
- Building behind a TLS-intercepting proxy: pass the proxy CA as the `extra_ca` build secret (`docker build --secret id=extra_ca,src=ca.crt ...`).
