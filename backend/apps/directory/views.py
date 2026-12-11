from datetime import date
from typing import Any

from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.facilities.models import Facility

from . import search
from .serializers import (
    DoctorCardSerializer,
    DoctorProfileSerializer,
    FacilityBriefSerializer,
    FacilityProfileSerializer,
)

MAX_RESULTS = 300


class PublicPagination(PageNumberPagination):
    page_size = 20
    max_page_size = 50
    page_size_query_param = "page_size"


def _int(value: str | None) -> int | None:
    try:
        return int(value) if value else None
    except ValueError:
        raise serializers.ValidationError({"detail": "قيمة غير صحيحة"}) from None


class PublicView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []


@extend_schema(
    parameters=[
        OpenApiParameter("q", str),
        OpenApiParameter("specialty", int),
        OpenApiParameter("district", int),
        OpenApiParameter("facility", int),
        OpenApiParameter("available_today", bool),
    ],
    responses=DoctorCardSerializer(many=True),
)
class DoctorSearch(PublicView):
    def get(self, request: Request) -> Response:
        p = request.query_params
        available = timezone.localdate() if p.get("available_today") in ("1", "true") else None
        qs = search.doctors(
            q=p.get("q", "")[:80],
            specialty=_int(p.get("specialty")),
            district=_int(p.get("district")),
            facility=_int(p.get("facility")),
            available_on=available,
        )
        # A doctor with several specialties can match more than once: keep the best match.
        seen: set[int] = set()
        unique = []
        for member in qs[:MAX_RESULTS]:
            if member.pk not in seen:
                seen.add(member.pk)
                unique.append(member)
        paginator = PublicPagination()
        page = paginator.paginate_queryset(unique, request, view=self)
        return paginator.get_paginated_response(DoctorCardSerializer(page, many=True).data)


@extend_schema(
    parameters=[
        OpenApiParameter("q", str),
        OpenApiParameter("kind", str),
        OpenApiParameter("district", int),
    ],
)
class FacilitySearch(generics.ListAPIView[Facility]):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    serializer_class = FacilityBriefSerializer
    pagination_class = PublicPagination

    def get_queryset(self) -> Any:
        p = self.request.query_params
        kind = p.get("kind")
        if kind and kind not in Facility.Kind.values:
            raise serializers.ValidationError({"kind": "نوع غير صحيح"})
        return search.facilities(q=p.get("q", "")[:80], kind=kind, district=_int(p.get("district")))


class FacilityProfile(PublicView):
    @extend_schema(responses=FacilityProfileSerializer)
    def get(self, request: Request, pk: int) -> Response:
        facility = get_object_or_404(
            Facility.objects.select_related("district"), pk=pk, status=Facility.Status.APPROVED
        )
        return Response(FacilityProfileSerializer(facility).data)


class DoctorProfile(PublicView):
    @extend_schema(responses=DoctorProfileSerializer)
    def get(self, request: Request, pk: int) -> Response:
        member = get_object_or_404(search.doctors(), pk=pk)
        return Response(DoctorProfileSerializer(member).data)


_ = date
