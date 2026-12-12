"""Pilot load scenarios for Sehati (docs/ops/load-test.md).

Patients search, open doctor profiles and free slots, book, follow their queue and read
their record; receptionists watch the desk. Tokens come from `manage.py make_load_users`
(fake accounts only; LOAD_USERS points at the JSON file).

    locust -f loadtest/locustfile.py --host https://staging.example -u 200 -r 10 -t 10m
"""

from __future__ import annotations

import json
import os
import random
from datetime import UTC, date, datetime, timedelta
from typing import Any

from locust import HttpUser, between, events, task


def today_in_aden() -> date:
    """The server's "today" (Asia/Aden, UTC+3); the runner's clock is UTC, so near
    midnight today_in_aden() is yesterday in Yemen and the API rejects it as past."""
    return (datetime.now(UTC) + timedelta(hours=3)).date()

DATA: dict[str, Any] = json.load(
    open(os.environ.get("LOAD_USERS", "load-users.json"))
)  # noqa: SIM115
QUERIES = ["أطفال", "باطنية", "نساء", "د. منى", "الحكيمي", "عيون", ""]
P95_LIMIT_MS = float(os.environ.get("P95_LIMIT_MS", "800"))


def _ok_or_refused(response: Any) -> None:
    """A full slot or a duplicate booking is a business answer, not an error."""
    if response.status_code in (400, 409, 429) or response.ok:
        response.success()
    else:
        response.failure(f"HTTP {response.status_code}")


class Patient(HttpUser):
    weight = 9
    wait_time = between(2, 8)

    def on_start(self) -> None:
        token = random.choice(DATA["patients"])  # noqa: S311 - load test, not security
        self.client.headers["Authorization"] = f"Bearer {token}"
        self.doctor = random.choice(DATA["doctors"])  # noqa: S311

    @task(5)
    def search(self) -> None:
        q = random.choice(QUERIES)  # noqa: S311
        self.client.get(
            "/api/v1/search/doctors/", params={"q": q}, name="search doctors"
        )

    @task(4)
    def doctor_and_slots(self) -> None:
        self.doctor = random.choice(DATA["doctors"])  # noqa: S311
        self.client.get(f"/api/v1/public/doctors/{self.doctor}/", name="doctor profile")
        day = (
            today_in_aden() + timedelta(days=random.randint(0, 6))
        ).isoformat()  # noqa: S311
        self.client.get(
            f"/api/v1/public/doctors/{self.doctor}/slots/",
            params={"date": day},
            name="doctor slots",
        )

    @task(1)
    def book(self) -> None:
        day = today_in_aden() + timedelta(days=random.randint(1, 6))  # noqa: S311
        with self.client.get(
            f"/api/v1/public/doctors/{self.doctor}/slots/",
            params={"date": day.isoformat()},
            name="doctor slots",
            catch_response=True,
        ) as response:
            _ok_or_refused(response)
            slots = response.json().get("slots", []) if response.ok else []
        free = [s for s in slots if isinstance(s, dict) and s.get("available")]
        if not free:
            return
        body = {
            "doctor": self.doctor,
            "date": day.isoformat(),
            "slot_start": random.choice(free)["start"],  # noqa: S311
            "source": "app",
        }
        with self.client.post(
            "/api/v1/appointments/", json=body, name="book", catch_response=True
        ) as response:
            _ok_or_refused(response)

    @task(4)
    def my_appointments(self) -> None:
        """The app polls this while the patient waits for their turn."""
        self.client.get("/api/v1/me/appointments/", name="my appointments")

    @task(2)
    def record(self) -> None:
        self.client.get("/api/v1/me/record/", name="my record")


class Receptionist(HttpUser):
    weight = 1
    wait_time = between(3, 6)

    def on_start(self) -> None:
        desk = DATA.get("receptionist")
        if not desk:
            self.stop()
            return
        self.client.headers["Authorization"] = f"Bearer {desk['access']}"
        self.facility = desk["facility"]

    @task
    def desk(self) -> None:
        base = f"/api/v1/facilities/{self.facility}"
        self.client.get(f"{base}/queues/", name="desk queues")
        phone = (
            f"77{random.randint(1000000, 9999999)}"  # noqa: S311 - exact phone lookup
        )
        self.client.get(
            f"{base}/patients/", params={"phone": phone}, name="desk patient lookup"
        )


@events.quitting.add_listener
def _check_targets(environment: Any, **_: Any) -> None:
    """Exit code 1 when the pilot target is missed: any error, or p95 above the limit."""
    total = environment.stats.total
    p95 = total.get_response_time_percentile(0.95) or 0
    print(
        f"requests={total.num_requests} failures={total.num_failures} p95={p95:.0f}ms"
    )
    if total.num_requests == 0 or total.num_failures > 0 or p95 > P95_LIMIT_MS:
        environment.process_exit_code = 1
