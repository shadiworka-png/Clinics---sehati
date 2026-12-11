from collections.abc import AsyncIterator, Callable
from datetime import date, time
from typing import Any

import pytest
import pytest_asyncio
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.db import connections
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.booking import live, queue
from apps.booking.models import Appointment
from apps.patients.models import Patient
from apps.staff.models import StaffMembership, WorkingHours
from config.asgi import application
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


def setup_world() -> dict[str, Any]:
    clinic = make_facility()
    doctor_user = add_member(clinic, "doctor")
    doctor = StaffMembership.objects.get(user=doctor_user, role="doctor")
    for weekday in range(7):
        WorkingHours.objects.create(
            membership=doctor, weekday=weekday, start_time=time(0), end_time=time(23, 59)
        )
    patient_user = make_user(full_name="منى")
    patient = Patient.objects.create(
        user=patient_user, full_name="منى", date_of_birth=date(1990, 1, 1), sex="female"
    )
    receptionist = add_member(clinic, "receptionist")
    owner = StaffMembership.objects.get(facility=clinic, role="owner").user
    return {
        "clinic": clinic,
        "doctor": doctor,
        "doctor_user": doctor_user,
        "patient_user": patient_user,
        "patient": patient,
        "receptionist": receptionist,
        "owner": owner,
    }


def join_queue(world: dict[str, Any], name: str = "حضوري") -> Appointment:
    patient = Patient.objects.create(full_name=name, date_of_birth=date(1990, 1, 1), sex="male")
    return queue.join(
        patient=patient,
        doctor=world["doctor"],
        service_id=None,
        source="desk",
        by=world["receptionist"],
        online=False,
    )


def ticket(user: User, *, mfa: bool = True) -> str:
    response = client_for(user, mfa=mfa).post("/api/v1/ws-ticket/")
    assert response.status_code == 201
    return str(response.json()["ticket"])


def db(func: Callable[..., Any]) -> Callable[..., Any]:
    return database_sync_to_async(func)  # type: ignore[no-any-return]


def socket(path: str, origin: str | None = "http://localhost:3000") -> WebsocketCommunicator:
    headers = [(b"origin", origin.encode())] if origin else []
    return WebsocketCommunicator(application, path, headers=headers)


# --- HTTP: ticket and polling ----------------------------------------------------------------


def test_ticket_needs_login_and_is_single_use() -> None:
    assert APIClient().post("/api/v1/ws-ticket/").status_code == 401
    user = make_user()
    value = ticket(user)
    assert live.redeem_ticket(value) == (user, True)
    assert live.redeem_ticket(value) is None
    assert live.redeem_ticket("x" * 500) is None


def test_public_queue_status_has_numbers_only_and_etag() -> None:
    world = setup_world()
    first = join_queue(world, "سري")
    join_queue(world)
    q = queue.get_queue(world["doctor"], TODAY)
    url = f"/api/v1/public/queues/{q.pk}/status/"
    response = APIClient().get(url)
    assert response.status_code == 200
    body = response.json()
    assert body["waiting"] == 2
    assert body["serving_number"] is None
    assert "سري" not in response.content.decode()
    etag = response["ETag"]
    assert APIClient().get(url, HTTP_IF_NONE_MATCH=etag).status_code == 304
    queue.next_patient(q, world["receptionist"])
    changed = APIClient().get(url, HTTP_IF_NONE_MATCH=etag)
    assert changed.status_code == 200
    assert changed.json()["serving_number"] == first.queue_number
    assert changed.json()["version"] > body["version"]


def test_patient_live_supports_etag() -> None:
    world = setup_world()
    join_queue(world)
    mine = queue.join(
        patient=world["patient"],
        doctor=world["doctor"],
        service_id=None,
        source="web",
        by=world["patient_user"],
        online=True,
    )
    client = client_for(world["patient_user"])
    url = f"/api/v1/appointments/{mine.pk}/live/"
    first = client.get(url)
    assert first.json()["ahead"] == 1
    assert client.get(url, HTTP_IF_NONE_MATCH=first["ETag"]).status_code == 304


def test_public_status_hidden_for_unapproved_facility() -> None:
    world = setup_world()
    q = queue.get_queue(world["doctor"], TODAY)
    world["clinic"].status = "suspended"
    world["clinic"].save()
    assert APIClient().get(f"/api/v1/public/queues/{q.pk}/status/").status_code == 404


# --- WebSockets ------------------------------------------------------------------------------

live_db = pytest.mark.django_db(transaction=True, serialized_rollback=True)


@pytest_asyncio.fixture(autouse=True)
async def _close_worker_thread_connections() -> AsyncIterator[None]:
    """Consumers reach the database from a worker thread; close its connection afterwards."""
    yield
    await database_sync_to_async(connections.close_all)()


@live_db
@pytest.mark.usefixtures("concurrent_db")
@pytest.mark.asyncio
async def test_patient_socket_gets_position_updates() -> None:
    world = await db(setup_world)()
    ahead = await db(join_queue)(world)
    mine = await db(queue.join)(
        patient=world["patient"],
        doctor=world["doctor"],
        service_id=None,
        source="web",
        by=world["patient_user"],
        online=True,
    )
    value = await db(ticket)(world["patient_user"])
    communicator = socket(f"/ws/appointments/{mine.pk}/?ticket={value}")
    connected, _ = await communicator.connect()
    assert connected
    first = await communicator.receive_json_from()
    assert first["type"] == "position"
    assert first["ahead"] == 1
    q = await db(queue.get_queue)(world["doctor"], TODAY)
    await db(queue.next_patient)(q, world["receptionist"])
    update = await communicator.receive_json_from()
    assert update["ahead"] == 0
    assert update["serving_number"] == ahead.queue_number
    await communicator.disconnect()


@live_db
@pytest.mark.usefixtures("concurrent_db")
@pytest.mark.asyncio
async def test_sockets_refuse_bad_tickets_and_strangers() -> None:
    world = await db(setup_world)()
    appointment = await db(join_queue)(world)
    # No ticket.
    communicator = socket(f"/ws/appointments/{appointment.pk}/")
    connected, code = await communicator.connect()
    assert (connected, code) == (False, 4401)
    # A valid ticket for someone who does not own the appointment.
    stranger = await db(make_user)()
    value = await db(ticket)(stranger)
    communicator = socket(f"/ws/appointments/{appointment.pk}/?ticket={value}")
    connected, code = await communicator.connect()
    assert (connected, code) == (False, 4403)
    # A ticket cannot be reused.
    communicator = socket(f"/ws/appointments/{appointment.pk}/?ticket={value}")
    connected, code = await communicator.connect()
    assert (connected, code) == (False, 4401)
    # Foreign browser origins are rejected before anything else.
    value = await db(ticket)(world["receptionist"])
    communicator = socket(
        f"/ws/facilities/{world['clinic'].pk}/queues/?ticket={value}", origin="https://evil.example"
    )
    connected, _ = await communicator.connect()
    assert not connected


@live_db
@pytest.mark.usefixtures("concurrent_db")
@pytest.mark.asyncio
async def test_facility_socket_for_front_desk_only() -> None:
    world = await db(setup_world)()
    path = f"/ws/facilities/{world['clinic'].pk}/queues/"
    # The doctor is staff but not front desk.
    value = await db(ticket)(world["doctor_user"])
    connected, code = await socket(f"{path}?ticket={value}").connect()
    assert (connected, code) == (False, 4403)
    # The owner needs the second factor.
    value = await db(ticket)(world["owner"], mfa=False)
    connected, code = await socket(f"{path}?ticket={value}").connect()
    assert (connected, code) == (False, 4403)
    # A native app (no Origin header) at the front desk is fine.
    value = await db(ticket)(world["receptionist"])
    communicator = socket(f"{path}?ticket={value}", origin=None)
    connected, _ = await communicator.connect()
    assert connected
    assert await communicator.receive_json_from() == {"type": "ready"}
    appointment = await db(join_queue)(world, "سري")
    message = await communicator.receive_json_from()
    assert message["type"] == "queue.changed"
    assert "سري" not in str(message)
    assert appointment.queue_number == 1
    await communicator.disconnect()
