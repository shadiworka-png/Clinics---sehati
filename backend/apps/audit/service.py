"""Single entry point for writing audit records."""

from typing import Any

from django.db import models
from django.http import HttpRequest
from rest_framework.request import Request

from apps.core.logging import request_id_var

from .models import AuditLog


def client_ip(request: HttpRequest | Request | None) -> str | None:
    if request is None:
        return None
    # Behind the production reverse proxy, REMOTE_ADDR is set from X-Forwarded-For by the proxy
    # layer configuration; we never trust the raw header here.
    return request.META.get("REMOTE_ADDR") or None


def record(
    action: str,
    *,
    request: HttpRequest | Request | None = None,
    actor: Any = None,
    target: models.Model | None = None,
    facility_id: int | None = None,
    patient_id: int | None = None,
    **metadata: Any,
) -> AuditLog:
    if actor is None and request is not None:
        user = getattr(request, "user", None)
        actor = user if user is not None and user.is_authenticated else None
    return AuditLog.objects.create(
        actor=actor,
        action=action,
        target_type=target._meta.label_lower if target is not None else "",
        target_id=str(target.pk) if target is not None else "",
        facility_id=facility_id,
        patient_id=patient_id,
        ip_address=client_ip(request),
        request_id=request_id_var.get(),
        metadata=metadata,
    )
