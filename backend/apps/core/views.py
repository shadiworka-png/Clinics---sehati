from django.conf import settings
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import health

_HealthSerializer = inline_serializer(
    name="Health",
    fields={
        "status": serializers.ChoiceField(choices=["ok", "degraded"]),
        "checks": serializers.DictField(child=serializers.ChoiceField(choices=["ok", "fail"])),
    },
)


class HealthView(APIView):
    """Readiness check: database and cache; in production also the scheduler and backups."""

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes: list[type] = []  # probes must never be rate limited

    @extend_schema(responses={200: _HealthSerializer, 503: _HealthSerializer})
    def get(self, request: Request) -> Response:
        checks = {
            "database": "ok" if health.check_database() else "fail",
            "cache": "ok" if health.check_cache() else "fail",
        }
        if settings.HEALTH_CHECK_SCHEDULER:
            checks["scheduler"] = "ok" if health.check_scheduler() else "fail"
        if settings.BACKUP_STATUS_FILE:
            checks["backup"] = "ok" if health.check_backup(settings.BACKUP_STATUS_FILE) else "fail"
        healthy = all(value == "ok" for value in checks.values())
        return Response(
            {"status": "ok" if healthy else "degraded", "checks": checks},
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class LivenessView(APIView):
    """Cheap liveness probe that touches no dependency."""

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes: list[type] = []  # probes must never be rate limited

    @extend_schema(
        responses=inline_serializer(name="Liveness", fields={"status": serializers.CharField()})
    )
    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


class AppConfigView(APIView):
    """Public settings for the patient app: minimum version (forced update) and support."""

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []

    @extend_schema(
        responses=inline_serializer(
            name="AppConfig",
            fields={
                "min_version": serializers.CharField(),
                "latest_version": serializers.CharField(),
                "download_url": serializers.CharField(),
                "support_phone": serializers.CharField(),
            },
        )
    )
    def get(self, request: Request) -> Response:
        from django.conf import settings

        response = Response(
            {
                "min_version": settings.APP_MIN_VERSION,
                "latest_version": settings.APP_LATEST_VERSION,
                "download_url": settings.APP_DOWNLOAD_URL,
                "support_phone": settings.SUPPORT_PHONE,
            }
        )
        response["Cache-Control"] = "public, max-age=300"
        return response
