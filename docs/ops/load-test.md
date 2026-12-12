# Load testing

Scenarios live in `loadtest/locustfile.py` (Locust 2.48). They mimic the Taiz pilot:

| Who | Share | What they do (wait 2–8 s between steps) |
|---|---|---|
| Patients | 90% | search doctors, open a doctor's profile and free slots, book a slot, poll "my appointments" while waiting (the live queue), read their record |
| Receptionists | 10% | watch the desk queues and look patients up by phone |

The test passes when there are **no errors** and the **95th percentile stays under 800 ms** (the run exits with code 1 otherwise). Refused bookings (slot taken, 400/409) count as answers, not errors.

## Running it

Only against development or staging with fake data, never production.

```bash
cd backend
python manage.py seed_demo
python manage.py make_load_users --count 200 --out /tmp/load-users.json   # DEBUG only
# Rate limits are per IP: one load machine looks like one very busy user.
THROTTLE_ANON=100000/min THROTTLE_USER=100000/min THROTTLE_AUTH=100000/min \
  gunicorn config.asgi:application -k uvicorn_worker.UvicornWorker --workers 4 --bind 127.0.0.1:8000
cd ..
LOAD_USERS=/tmp/load-users.json uvx locust==2.48.0 -f loadtest/locustfile.py --headless \
  --host http://127.0.0.1:8000 -u 200 -r 20 -t 10m --csv /tmp/load
```

Access tokens from `make_load_users` last `JWT_ACCESS_MINUTES` (15 by default): raise it on staging for runs longer than that. CI runs a 30-user, one-minute smoke test on every push.

## Results (2026-12-12)

Server: the build sandbox, 4 vCPU and 15 GB RAM, shared with Locust itself; PostgreSQL 16 and Redis on the same machine; backend under gunicorn with 4 uvicorn workers. A real 4 vCPU / 8 GB server without Locust on it should do better.

| Run | Users | Duration | Requests | Failures | Median | p95 | p99 | Throughput |
|---|---|---|---|---|---|---|---|---|
| First run | 200 | 3 min | 9,626 | 38% | 32 ms | 100 ms | 240 ms | 53 req/s |
| After the fix | 200 | 5 min | 16,280 | **0** | 27 ms | **68 ms** | 150 ms | 54 req/s |

| Endpoint | p95 (after the fix) |
|---|---|
| Book a slot | 91 ms |
| Doctor's free slots | 48 ms |
| Doctor profile | 67 ms |
| Search doctors | 61 ms |
| My appointments (queue polling) | 53 ms |
| My record | 64 ms |
| Desk queues | 110 ms |
| Desk patient lookup | 46 ms |

The pilot target (200 concurrent users, p95 under 800 ms, no errors) is met with a wide margin.

## What the first run found

1. **Database connections ran out (HTTP 500).** Under ASGI each request to a normal Django view runs in a thread, and with persistent connections (`CONN_MAX_AGE=60`) every thread kept its own connection until PostgreSQL refused new ones ("remaining connection slots are reserved"). Fixed: each process now uses a bounded connection pool (`DB_POOL_MAX_SIZE`, default 10) and no per-thread persistent connections. Keep `workers × DB_POOL_MAX_SIZE + Celery` below PostgreSQL's `max_connections` (100 by default).
2. **Rate limits are per IP address.** All test users came from one machine, so the public pages hit the per-IP limits (HTTP 429). In Yemen many mobile users share one public IP (carrier-grade NAT), so the same can happen to real users. The defaults (`THROTTLE_ANON=60/min`, `THROTTLE_USER=600/min`) stay for the pilot; the runbook says to watch the share of 429 answers in the logs and raise them if real users are blocked.
