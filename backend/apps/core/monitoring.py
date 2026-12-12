"""Error tracking (Sentry protocol: sentry.io or self-hosted GlitchTip), off without a DSN.

Medical data must never leave the server in an error report. Only the error type, the
stack trace (without local variables), the URL path, the HTTP method and the user id are
sent: no request bodies, query strings, cookies, headers, phone numbers or names.
"""

from __future__ import annotations

import re
from typing import Any

_ID_IN_PATH = re.compile(r"/\d+(?=/|$)")
_KEEP_REQUEST = ("method", "url")


def scrub_event(event: dict[str, Any], hint: dict[str, Any] | None = None) -> dict[str, Any]:
    """`before_send`: keep only what is needed to find the bug."""
    request = event.get("request")
    if isinstance(request, dict):
        url = str(request.get("url", "")).split("?", 1)[0]
        kept = {k: request[k] for k in _KEEP_REQUEST if k in request}
        kept["url"] = _ID_IN_PATH.sub("/{id}", url)
        event["request"] = kept
    user = event.get("user")
    if isinstance(user, dict):
        event["user"] = {"id": user["id"]} if "id" in user else {}
    for key in ("extra", "contexts_trace_data"):
        event.pop(key, None)
    for exception in (event.get("exception") or {}).get("values", []) or []:
        for frame in (exception.get("stacktrace") or {}).get("frames", []) or []:
            frame.pop("vars", None)
    # Log messages can quote anything; keep the template, drop the arguments.
    logentry = event.get("logentry")
    if isinstance(logentry, dict):
        logentry.pop("params", None)
        if "message" in logentry:
            logentry.pop("formatted", None)
    breadcrumbs = event.get("breadcrumbs")
    if isinstance(breadcrumbs, dict):
        breadcrumbs["values"] = [
            {k: v for k, v in crumb.items() if k in ("timestamp", "category", "level", "type")}
            for crumb in breadcrumbs.get("values", [])
        ]
    return event


def init_sentry(dsn: str, *, environment: str, release: str, traces_rate: float) -> None:
    if not dsn:
        return
    import sentry_sdk
    from sentry_sdk.integrations.celery import CeleryIntegration
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        release=release or None,
        integrations=[DjangoIntegration(), CeleryIntegration()],
        # Collect nothing personal; scrub_event is the second line of defence.
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "off"}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            "queues": False,
            "stack_frame_variables": False,
            "frame_context_lines": 0,
        },
        max_request_body_size="never",
        traces_sample_rate=traces_rate,
        before_send=scrub_event,  # type: ignore[arg-type]
    )
