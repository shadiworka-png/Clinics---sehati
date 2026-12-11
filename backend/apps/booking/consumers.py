"""WebSocket consumers. Authentication is a single-use ticket from POST /api/v1/ws-ticket/."""

from dataclasses import asdict
from typing import Any
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db.models import Q

from apps.access.permissions import active_roles
from apps.accounts.models import User
from apps.facilities.models import Facility
from apps.staff.models import Role

from . import live, queue
from .models import Appointment

UNAUTHENTICATED = 4401
FORBIDDEN = 4403


def _ticket(scope: dict[str, Any]) -> str:
    query = parse_qs(scope.get("query_string", b"").decode())
    return str((query.get("ticket") or [""])[0])


class AppointmentConsumer(AsyncJsonWebsocketConsumer):  # type: ignore[misc]
    """A patient's own appointment: position and wait, pushed on every queue change."""

    appointment_id: int
    group: str | None = None

    async def connect(self) -> None:
        redeemed = await database_sync_to_async(live.redeem_ticket)(_ticket(self.scope))
        if redeemed is None:
            await self.close(code=UNAUTHENTICATED)
            return
        user, _ = redeemed
        self.appointment_id = int(self.scope["url_route"]["kwargs"]["pk"])
        queue_id = await database_sync_to_async(self._queue_for)(user)
        if queue_id is None:
            await self.close(code=FORBIDDEN)
            return
        self.group = live.queue_group(queue_id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        await self.send_position()

    def _queue_for(self, user: User) -> int | None:
        appointment = (
            Appointment.objects.filter(pk=self.appointment_id)
            .filter(Q(patient__user=user) | Q(patient__manager=user))
            .select_related("doctor")
            .first()
        )
        if appointment is None:
            return None
        return queue.get_queue(appointment.doctor, appointment.date).pk

    def _position(self) -> dict[str, Any]:
        appointment = Appointment.objects.select_related("doctor", "service").get(
            pk=self.appointment_id
        )
        return {"type": "position", **asdict(queue.position(appointment))}

    async def send_position(self) -> None:
        await self.send_json(await database_sync_to_async(self._position)())

    async def queue_changed(self, event: dict[str, Any]) -> None:
        await self.send_position()

    async def disconnect(self, code: int) -> None:
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)


class FacilityQueuesConsumer(AsyncJsonWebsocketConsumer):  # type: ignore[misc]
    """Front-desk screens: a small "queue changed" signal; details come from the API."""

    group: str | None = None

    async def connect(self) -> None:
        redeemed = await database_sync_to_async(live.redeem_ticket)(_ticket(self.scope))
        if redeemed is None:
            await self.close(code=UNAUTHENTICATED)
            return
        user, mfa = redeemed
        facility_id = int(self.scope["url_route"]["kwargs"]["facility_pk"])
        if not await database_sync_to_async(self._allowed)(user, mfa, facility_id):
            await self.close(code=FORBIDDEN)
            return
        self.group = live.facility_group(facility_id)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        await self.send_json({"type": "ready"})

    @staticmethod
    def _allowed(user: User, mfa: bool, facility_id: int) -> bool:
        facility = Facility.objects.filter(pk=facility_id).first()
        if facility is None or not facility.is_approved:
            return False
        roles = active_roles(user, facility)
        if Role.RECEPTIONIST in roles:
            return True
        return Role.OWNER in roles and mfa

    async def queue_changed(self, event: dict[str, Any]) -> None:
        await self.send_json(
            {"type": "queue.changed", "queue": event["queue"], "version": event["version"]}
        )

    async def disconnect(self, code: int) -> None:
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)
