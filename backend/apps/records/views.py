from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.request import Request

from apps.access.permissions import IsPlatformAdmin
from apps.audit.models import AuditLog
from apps.audit.service import record

from . import icd10
from .models import Icd10Code
from .serializers import Icd10Serializer


class Icd10Search(generics.ListAPIView[Icd10Code]):
    """Diagnosis picker: search by code or by Arabic/English name (spelling tolerant)."""

    serializer_class = Icd10Serializer

    @extend_schema(parameters=[OpenApiParameter("q", str)])
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Icd10Code]:
        return icd10.search(self.request.query_params.get("q", "")[:100])


class AdminIcd10List(generics.ListCreateAPIView[Icd10Code]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = Icd10Serializer

    def get_queryset(self) -> QuerySet[Icd10Code]:
        return icd10.search(self.request.query_params.get("q", "")[:100], include_inactive=True)

    def perform_create(self, serializer: Icd10Serializer) -> None:  # type: ignore[override]
        code = serializer.save()
        record(AuditLog.Action.CREATE, request=self.request, target=code, code=code.code)


class AdminIcd10Detail(generics.RetrieveUpdateAPIView[Icd10Code]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = Icd10Serializer
    queryset = Icd10Code.objects.all()
    http_method_names = ["get", "patch"]

    def perform_update(self, serializer: Icd10Serializer) -> None:  # type: ignore[override]
        code = serializer.save()
        record(AuditLog.Action.UPDATE, request=self.request, target=code, code=code.code)
