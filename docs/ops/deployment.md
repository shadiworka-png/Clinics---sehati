# Deployment guide

How to put Sehati on one Linux server with `docker-compose.prod.yml`. The same steps work for a staging server: use another domain and the demo data (`seed_demo` only runs with `DJANGO_DEBUG=true`, so staging for demos runs the development settings).

## 1. What you need

| Item | Pilot size |
|---|---|
| Server | Any Linux with Docker Engine 24+ and the compose plugin. 4 vCPU, 8 GB RAM, 100 GB SSD. In Yemen or abroad (owner's choice, SPEC §6). |
| Domain | e.g. `sehati.example`, with an A (and AAAA) record pointing at the server. |
| Open ports | 80 and 443 (TCP) and 443 (UDP, HTTP/3). Nothing else: the database, Redis and the uptime monitor listen only inside the server. |
| Accounts | SMS gateway (needed for sign-in), Firebase (push), optional error tracking (sentry.io or GlitchTip) and an off-site bucket for backups. See `providers.md`. |
| Keys kept offline by the owner | the backup private key (`age`), a copy of `FIELD_ENCRYPTION_KEYS`, and the `.env.prod` file. |

## 2. First deploy

```bash
# as a sudo user on the server
sudo apt-get install -y git age
git clone https://github.com/shadiworka-png/clinics---sehati.git sehati && cd sehati
git checkout <release tag or main>

# 1. The backup key pair. Do this on the OWNER'S computer, not on the server:
#      age-keygen -o sehati-backup-key.txt     (keep this file offline, two copies)
#      age-keygen -y sehati-backup-key.txt     (prints the public key age1...)
# 2. Settings
cp .env.prod.example .env.prod && chmod 600 .env.prod
nano .env.prod      # every CHANGE_ME; BACKUP_AGE_RECIPIENT = the public key from step 1
#    FIELD_ENCRYPTION_KEYS: python3 -c "import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
# 3. Start
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.prod ps
```

The `migrate` service runs the database migrations and collects static files, then exits; the backend starts after it. Caddy requests the TLS certificate on first start (the domain must already point at the server).

Then:

```bash
alias dc='docker compose -f docker-compose.prod.yml --env-file .env.prod'
dc exec backend python manage.py create_platform_admin --phone 7XXXXXXXX --name "اسم المدير"
curl -s https://<domain>/api/health/       # {"status":"ok", "checks": {... "scheduler":"ok", "backup":"fail"}}
dc exec backup backup.sh                    # first backup now; "backup" turns ok
```

The platform admin signs in on the web, sets up the authenticator app (second factor) and can then approve facilities.

## 3. Uptime alerts

1. Open the monitor through an SSH tunnel: `ssh -L 3001:localhost:3001 <server>`, then http://localhost:3001. Create the admin account.
2. Add monitors (HTTP, every 60 s): `https://<domain>/` and `https://<domain>/api/health/` (it fails when the database, Redis, the scheduler or the nightly backup are not OK).
3. Add a notification (Telegram is the easiest in Yemen; e-mail and SMS also work) and attach it to both monitors.
4. A monitor on the same server cannot report the server itself being down. Add one free external monitor too (for example UptimeRobot or Better Stack) on `https://<domain>/api/health/`.

## 4. Updates

```bash
cd sehati && git fetch && git checkout <new tag>
dc build && dc up -d          # migrate runs again before the backend restarts
dc ps && curl -s https://<domain>/api/health/
```

Downtime is a few seconds while containers restart. Before an update that changes the database, take a backup first (`dc exec backup backup.sh`).

**Rollback:** `git checkout <previous tag> && dc build && dc up -d`. Migrations are not reversed automatically: if the new version changed the database and the old one cannot run on it, restore the backup taken before the update (runbook, "Restore").

## 5. Environment reference

Every setting is in `.env.prod.example` with a comment. The ones that matter most:

| Setting | Notes |
|---|---|
| `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY` | Long random values. Changing them signs everyone out. |
| `FIELD_ENCRYPTION_KEYS` | Encrypts sensitive fields and every uploaded file. **Losing it loses the data.** Rotation: put a new key first, keep the old one after it (runbook). |
| `SMS_PROVIDER` | The console provider sends nothing: real sign-in needs a gateway (`providers.md`). |
| `PAYMENT_MOCK_CONFIRM` | Must be `false` in production. |
| `SENTRY_DSN` | Optional error tracking; nothing personal or medical is sent. |
| `BACKUP_AGE_RECIPIENT` | Public key only. The private key never goes on the server. |
| `DB_POOL_MAX_SIZE` | Database connections per backend process (default 10). Keep processes × pool below 100. |
| `THROTTLE_ANON`, `THROTTLE_USER` | Rate limits per IP; see the runbook if many users share one mobile network address. |

## 6. Mobile app

Build the release APK with the production API address and publish it where patients download it (website or store):

```bash
cd mobile
flutter build apk --release --dart-define=API_BASE_URL=https://<domain>
```

Set `APP_LATEST_VERSION`, `APP_MIN_VERSION` and `APP_DOWNLOAD_URL` in `.env.prod` so old versions are asked to update. Push needs the Firebase files described in `providers.md`.
