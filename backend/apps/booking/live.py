"""Live queue updates: WebSocket tickets and broadcasts.

Messages carry no patient data. Facility screens get "queue N changed (version V)" and fetch the
details over the normal authenticated API; a patient's socket gets only their own position.
"""

import secrets
from typing import Any

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.cache import cache

from apps.accounts.models import User

from .models import DoctorQueue

TICKET_PREFIX = "ws-ticket:"


def queue_group(queue_id: int) -> str:
    return f"queue-{queue_id}"


def facility_group(facility_id: int) -> str:
    return f"facility-{facility_id}"


def issue_ticket(user: User, *, mfa: bool) -> str:
    ticket = secrets.token_urlsafe(32)
    cache.set(TICKET_PREFIX + ticket, {"uid": user.pk, "mfa": mfa}, settings.WS_TICKET_SECONDS)
    return ticket


def redeem_ticket(ticket: str) -> tuple[User, bool] | None:
    """Single use: the ticket is deleted on first use."""
    if not ticket or len(ticket) > 100:
        return None
    key = TICKET_PREFIX + ticket
    data: dict[str, Any] | None = cache.get(key)
    if data is None:
        return None
    cache.delete(key)
    user = User.objects.filter(pk=data["uid"], is_active=True).first()
    return (user, bool(data["mfa"])) if user else None


def queue_changed(queue: DoctorQueue) -> None:
    """Called after every committed change to a queue."""
    layer = get_channel_layer()
    if layer is None:
        return
    message = {"type": "queue.changed", "queue": queue.pk, "version": queue.version}
    async_to_sync(layer.group_send)(queue_group(queue.pk), message)
    async_to_sync(layer.group_send)(facility_group(queue.facility_id), message)
