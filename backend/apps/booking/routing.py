from typing import Any

from channels.security.websocket import OriginValidator
from django.conf import settings
from django.urls import path

from . import consumers


class WebOriginValidator(OriginValidator):  # type: ignore[misc]
    """Browsers must come from our own web origins; native apps send no Origin at all.

    Authentication is by single-use ticket (never a cookie), so this is defence in depth
    against cross-site WebSocket hijacking rather than the main control.
    """

    def __init__(self, application: Any) -> None:
        super().__init__(application, [])

    def valid_origin(self, parsed_origin: Any) -> bool:
        if parsed_origin is None:
            return True
        origin = f"{parsed_origin.scheme}://{parsed_origin.netloc}"
        allowed = {o.rstrip("/") for o in settings.CORS_ALLOWED_ORIGINS}
        hosts = set(settings.ALLOWED_HOSTS)
        return origin in allowed or (parsed_origin.hostname or "") in hosts or "*" in hosts


websocket_urlpatterns = [
    path("ws/appointments/<int:pk>/", consumers.AppointmentConsumer.as_asgi()),
    path("ws/facilities/<int:facility_pk>/queues/", consumers.FacilityQueuesConsumer.as_asgi()),
]
