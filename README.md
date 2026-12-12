# Sehati – منصة صحتي الموحدة

Digital health platform for Yemen (pilot: Taiz). Connects patients, clinics, labs and pharmacies around a consent-based unified medical record. Arabic, right-to-left UI.

- Specification: [`docs/SPEC.md`](docs/SPEC.md) (source of truth)
- Phase plans: [`docs/plans/`](docs/plans/)
- Changes: [`docs/CHANGELOG.md`](docs/CHANGELOG.md)

**Status:** Phases 0–4 approved and merged. Phases 5 (labs), 6 (e-prescriptions and pharmacies) and 7 (payments, billing and reports) built and merged under the owner's standing approval for phases 5–8.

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

### Demo data and first login

```bash
docker compose exec backend python manage.py seed_demo
```

This loads fake data: an approved clinic with three doctors, an emergency doctor on duty around the clock and a receptionist, today's queue with two walk-ins, a lab waiting for review, and patients including one possible duplicate. All phone numbers are fake (`+96770000xxxx`).

| Who | Phone to type on the login page |
|---|---|
| Platform admin | `700000001` |
| Clinic owner | `700000010` |
| Lab owner (pending review) | `700000011` |
| Receptionist | `700000030` |
| Doctor | `700000020` |
| Emergency doctor (on duty all day) | `700000023` |
| Patient (with a child) | `700000050` |

In development, SMS codes are printed in the worker log: `docker compose logs -f worker | grep "DEV SMS"`.
Admins and owners are asked to set up an authenticator app (Google Authenticator, Microsoft Authenticator, etc.) on first login.

### Try Phase 2 (booking and the live queue)

1. Open http://localhost:3000/search, pick "د. أنور ناجي الأغبري" (emergency, on duty all day) and press "انضم لطابور اليوم". Sign in as the patient `700000050`; you can book for yourself or for the child.
2. In another browser (or a private window) sign in as the receptionist `700000030`, open the clinic and press "شاشة الاستقبال". Press "التالي" and watch the patient's page update live.
3. Turn the network off in the browser's developer tools: the desk keeps working and shows "لا يوجد اتصال…". Turn it back on and everything syncs.
4. Sign in as the owner `700000010` and open the clinic: the "لوحة اليوم" tab shows today's numbers and "قواعد الحجز" holds the booking rules.

Reminders are sent by the `beat` service every 15 minutes (3 hours before an appointment).

To create the first real admin on a server: `python manage.py create_platform_admin --phone 7XXXXXXXX --name "..."`.

### Try Phase 3 (the patient app)

Download `sehati-apks` from the latest CI run (Actions → CI → Artifacts) and install the APK for your phone (`arm64-v8a` for most phones). CI builds point to the emulator address; to use the app against your own backend build it yourself:

```bash
cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000          # Android emulator
flutter build apk --release --split-per-abi --dart-define=API_BASE_URL=https://api.example.org
```

Sign in as the patient `700000050`, find "د. أنور ناجي الأغبري", join today's queue for the child, then press "التالي" on the web front desk (receptionist `700000030`) and watch the app. Push notifications need the owner's Firebase project; add `--dart-define=FIREBASE_API_KEY=… FIREBASE_APP_ID=… FIREBASE_PROJECT_ID=… FIREBASE_SENDER_ID=…` to the build (CI takes them from the repository secrets of the same names) and set `FCM_PROJECT_ID` and `FCM_CREDENTIALS_JSON` on the backend. Without them the app works and notifications go by SMS.

### Try Phase 4 (medical record and consent)

1. Sign in on the web as the patient `700000050` and open "سجلي الطبي": a past visit, allergies and the access log.
2. Join today's queue with "د. أنور ناجي الأغبري" (clinic مجمع الأمل) and with "د. هشام علي الصلوي" (clinic مستوصف السلام).
3. Sign in as `700000023`, open the clinic, press "عيادتي اليوم", open the patient and record a visit with a diagnosis and a file.
4. Sign in as `700000024` at the other clinic: only that clinic's notes are visible. Press "طلب الاطلاع على السجل", read the code from the worker log (`DEV SMS`) and enter it; the whole record appears. Revoke from the patient's "من يحق له الاطلاع" tab and it disappears again.
5. Try "دخول طارئ" as the second doctor, then review it as the admin at `/admin/emergency`.

In the app, "سجلي الطبي" is in the account tab; the first visit asks you to choose a 4-digit PIN.

### Try Phase 5 (labs and test results)

1. Sign in as the patient `700000050` and join today's queue with "د. أنور ناجي الأغبري".
2. Sign in as `700000023`, open the patient from "عيادتي اليوم" and use "طلب تحاليل" to order, for example, "الهيموجلوبين" and "سكر صائم". The order code is shown and texted to the patient.
3. As the patient, open "سجلي الطبي" → "التحاليل", press "اختر مختبرًا" and pick a lab (or skip this and just give the code at the lab).
4. Sign in as the lab staff `700000040`, open "مختبر النور الطبي" → "فتح المختبر", enter the code and the last 4 digits of the patient's phone, receive, mark the sample, enter results and press "إصدار النتائج".
5. The doctor sees the result under "نتائج تحاليل جاهزة"; the patient sees it (low values in red) on the web and in the app.

The demo patient also has an older finished result (low hemoglobin) to look at straight away.

### Try Phase 6 (e-prescriptions and pharmacies)

1. Sign in as the patient `700000050` and join today's queue with "د. أنور ناجي الأغبري".
2. Sign in as `700000023`, open the patient and use "وصفة طبية": search a medicine (Arabic, generic or trade name), fill dose and frequency, optionally "حفظ كقالب", then "إصدار الوصفة". The code is shown and texted to the patient.
3. As the patient, open "سجلي الطبي" → "الوصفات" to see the code and "صيدليات يتوفر فيها الدواء".
4. Sign in as the pharmacist `700000041`, open "صيدلية الشفاء" → "فتح الصيدلية". Under "المخزون" download the Excel sheet, change some statuses and upload it. Under "صرف الوصفات" enter the code and the last 4 digits of the patient's phone, set the quantities and press "تسجيل الصرف" (part now, the rest later).

The demo patient also has an open prescription (code `RXDEMO35`) to look at straight away.

### Try Phase 7 (payments, billing and reports)

1. Sign in as the receptionist `700000030`, open "مجمع الأمل الطبي" → "الفواتير والتقارير" (or "فاتورة" next to a finished visit on the desk). Add lines, press "حفظ وإصدار", record a cash payment and print the receipt.
2. Sign in as the patient `700000050`, open "فواتيري", choose the waiting invoice and "ادفع بالمحفظة". The mock wallet asks you to confirm; no real money moves.
3. Sign in as the owner `700000010`: "التقارير" shows the money by day and by cash or wallet, with "تنزيل Excel"; "الاشتراك" shows the plan.
4. As the platform admin open "الباقات والتقارير" for plans, subscriptions, the platform report and anonymized health statistics.

Real wallets are not connected yet; they plug into the same interface once chosen.

### Try Phase 8 (launch readiness)

1. Open `/terms` and `/privacy` (linked in every footer). Sign in with a new number: the sign-in screen says that continuing accepts them.
2. As a new patient open "سجلي الطبي": a short explainer of who can see the record comes first, once.
3. Sign in as the pharmacist `700000041` and dispense a prescription with ترامادول (a controlled medicine): it goes out whole, after ticking the ID check.
4. Production: `docker-compose.prod.yml` with `docs/ops/deployment.md`; daily work in `docs/ops/runbook.md`; adding the SMS gateway and wallets in `docs/ops/providers.md`; what is left before launch in `docs/go-live-checklist.md`.

## Run without Docker

Backend (needs PostgreSQL and Redis running locally):

```bash
cd backend
uv sync
export DJANGO_SECRET_KEY=dev-only DATABASE_URL=postgres://sehati:sehati@localhost/sehati REDIS_URL=redis://localhost:6379/0
uv run python manage.py migrate
uv run uvicorn config.asgi:application --reload --port 8000   # HTTP + WebSockets
uv run celery -A config worker -l INFO   # in another terminal
uv run celery -A config beat -l INFO     # reminders, in another terminal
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

# mobile
cd mobile
dart format --output=none --set-exit-if-changed lib test && flutter analyze && flutter test
```

After changing Python dependencies, regenerate the Docker requirement files:

```bash
cd backend
uv export --frozen --no-dev --no-emit-project -o requirements.txt
uv export --frozen --only-dev --no-emit-project -o requirements-dev.txt
```

## End-to-end test

The full Phase 1 flow (owner registers → admin approves → owner adds staff → receptionist signs in) and the Phase 2 day (patient joins the queue → receptionist calls patients live → offline work syncs) run against a real backend with `seed_demo` data:

```bash
# backend with SMS_PROVIDER=apps.accounts.sms.FileSMSProvider and CELERY_TASK_ALWAYS_EAGER=true, then:
cd web
E2E_BACKEND_DIR=../backend E2E_BASE_URL=http://localhost:3000 npx playwright test
```

CI runs this in the "End-to-end" job.

The patient app has its own full flow (sign in → book for a child → desk calls "next" → live page → cancel) in `mobile/integration_test/`. CI runs it on an Android 8.0 emulator against a real backend (1 GB requested; the emulator enforces 1.5 GB for 64-bit images); locally, with an emulator running and the backend above on port 8000:

```bash
mkdir -p /tmp/sms && SMS_OUTBOX_FILE=/tmp/sms/outbox.jsonl ...   # backend as above
python3 -m http.server 8090 --directory /tmp/sms &               # lets the test read SMS codes
cd mobile
flutter drive --driver=test_driver/integration_test.dart --target=integration_test/patient_flow_test.dart
```

## Architecture notes

- Browser → Next.js only. The Next.js server keeps JWTs in httpOnly cookies and proxies `/api/backend/*` to Django `/api/v1/*`.
- Django enforces every permission; the web app never decides access.
- Set `TRUSTED_PROXY_NETWORKS` to the web server / reverse proxy addresses so rate limits see real client IPs.
- Production: Caddy terminates TLS and routes `/api/backend/*` and `/api/session/*` to Next.js, other `/api/*` and `/ws/*` to Django, everything else to Next.js (`infra/caddy/Caddyfile`).
- Backups: `infra/backup/backup.sh` (nightly, `age`-encrypted), `restore.sh`, and `test-restore.sh`, which CI runs on every push.
- Load tests: `loadtest/locustfile.py`, how to run and results in `docs/ops/load-test.md`.

## Conventions

- All UI text is Arabic and lives in `web/messages/ar.json` (web) and `mobile/lib/l10n/app_ar.arb` (app); never hard-code strings in components.
- Use logical CSS (`ms-`, `pe-`, `start`, `end`), never `left`/`right`.
- Code, comments, commits and docs are in English.
- Never commit secrets or real patient data. Seed data uses fake Arabic names and phone numbers.
- Building behind a TLS-intercepting proxy: pass the proxy CA as the `extra_ca` build secret (`docker build --secret id=extra_ca,src=ca.crt ...`).
