# Runbook

Day-to-day operation of the production server. Commands assume the repository folder on the server and:

```bash
alias dc='docker compose -f docker-compose.prod.yml --env-file .env.prod'
```

## Daily (5 minutes)

- Uptime monitor: all green; no alerts overnight.
- `curl -s https://<domain>/api/health/`: every check `ok`. `backup` turns `fail` when the last backup is older than 26 hours.
- Error tracking (if set up): any new error types since yesterday.
- `dc logs --since 24h backend | grep -c '"status_code": 429'`: a jump means users are being rate limited (see "Many 429 answers").

## Weekly

- Disk: `df -h` (keep 30% free) and `du -sh /var/lib/docker/volumes/sehati-prod_backups`.
- Security updates: `sudo apt-get update && sudo apt-get upgrade`; reboot if the kernel changed (the stack starts by itself).
- Image updates: `dc pull && dc build --pull && dc up -d` in a quiet hour.

## Monthly restore drill

Proves the backups can be read with the offline key. On any machine with Docker, `age` and the PostgreSQL 16 client tools (never the production database):

```bash
# copy the newest backup off the server
scp <server>:/var/lib/docker/volumes/sehati-prod_backups/_data/daily/<newest>.tar.gz.age .
docker run -d --name drill -e POSTGRES_PASSWORD=drill -p 5433:5432 postgres:16-alpine
sleep 5
PGHOST=localhost PGPORT=5433 PGUSER=postgres PGPASSWORD=drill PGDATABASE=postgres \
  infra/backup/restore.sh <newest>.tar.gz.age sehati-backup-key.txt ./restored-media
PGHOST=localhost PGPORT=5433 PGUSER=postgres PGPASSWORD=drill psql -d postgres \
  -c "select count(*) from accounts_user" -c "select max(created_at) from audit_auditlog"
docker rm -f drill && rm -rf restored-media <newest>.tar.gz.age
```

Write the date and the counts in the operations log. CI runs the same backup and restore on every change (`infra/backup/test-restore.sh`).

## Alerts and what to do

| Alert | First steps |
|---|---|
| Site down (external monitor) | Is the server up (provider console)? `dc ps`; `dc logs --tail 100 caddy backend web`. Restart one service: `dc restart backend`. |
| `/api/health/` 503 | The response names the failing check. `database`: `dc logs db`, disk full? `cache`: `dc restart redis`. `scheduler`: `dc logs beat worker`, `dc restart beat worker`. `backup`: `dc logs backup`, then run `dc exec backup backup.sh` and read the error. |
| Certificate errors | `dc logs caddy`: the domain must point at the server and port 80 must be open for renewal. |
| Many 429 answers | Users behind one mobile network address share the per-IP limit. Raise `THROTTLE_ANON` (e.g. `300/min`) and `THROTTLE_USER` in `.env.prod`, then `dc up -d backend`. |
| SMS codes not arriving | Gateway balance and status page; `dc logs worker | grep -i sms`. Patients can still be served at the desk. |
| Slow pages | `dc stats`; database size and slow queries (`dc exec db psql -U sehati -c "select * from pg_stat_activity"`). Compare with `docs/ops/load-test.md`. |

## Restore (disaster)

Only with the owner's decision: restoring replaces live data with the backup's.

```bash
dc stop backend worker beat web
dc exec db dropdb -U sehati sehati && dc exec db createdb -U sehati sehati
# Bring the backup and the private key to the server for this only.
mkdir -m 700 restore && cp <backup>.tar.gz.age restore/b.age && cp sehati-backup-key.txt restore/key.txt
dc run --rm --user root -v "$PWD/restore:/restore:ro" -v sehati-prod_media:/media-rw backup \
  restore.sh /restore/b.age /restore/key.txt /media-rw
shred -u restore/key.txt && rm -rf restore
dc up -d
```

Then tell the facilities which hours of data were lost (between the backup and the incident).

## Rotating secrets

| Secret | How |
|---|---|
| `FIELD_ENCRYPTION_KEYS` | Generate a new key and put it **first**, keep the old ones after it (comma separated); `dc up -d`. New data uses the new key, old data stays readable. Never remove an old key while data encrypted with it exists. |
| `DJANGO_SECRET_KEY` / `JWT_SIGNING_KEY` | Replace and `dc up -d`; everyone signs in again. |
| Database / Redis passwords | Change in `.env.prod` and inside the service (`ALTER USER sehati PASSWORD '...'`; Redis reads it on restart); `dc up -d`. |
| `PAYMENT_WEBHOOK_SECRET` | Agree the new one with the wallet provider, then change it here. |
| Backup key | New key pair offline; new public key in `.env.prod`; keep the old private key as long as old backups exist. |
| A staff member leaves | The facility owner removes them on the staff page; an admin can deactivate any account. |

## Incident response (data breach or suspected one)

1. Contain: take the affected part offline (`dc stop web` keeps the API for the app, or stop everything), rotate the exposed secrets.
2. Preserve evidence: `dc logs > incident-<date>.log`, and export the audit log (`audit_auditlog`) for the period.
3. Find who and what: the audit log records every read of medical data with the account, facility and time.
4. Inform the owner at once; the owner decides on informing the facilities, the affected patients and the health authority, as Yemeni law requires.
5. Write up what happened and what changes, within a week.

## Requests from patients

| Request | How |
|---|---|
| "Who looked at my record?" | The patient sees it in the app and on the web (record, access log). |
| Correct personal details | The patient edits name and profile; facilities correct what they registered. |
| Close the account | Platform admin deactivates it (admin, users). Medical records stay for the period the law requires; they are not deleted on request. |
| A copy of the record | Facility prints it from the visit screens; a full export is a planned feature. |
