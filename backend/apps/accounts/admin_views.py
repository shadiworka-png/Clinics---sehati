from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.permissions import IsPlatformAdmin
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.core.text import normalize_arabic

from .models import User


class AdminUserSerializer(serializers.ModelSerializer[User]):
    roles = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "phone",
            "full_name",
            "is_active",
            "is_platform_admin",
            "date_joined",
            "last_login",
            "roles",
        )

    def get_roles(self, obj: User) -> list[dict[str, object]]:
        return [
            {"facility": m.facility_id, "role": m.role}
            for m in obj.memberships.all()
            if m.is_active
        ]


class ActiveSerializer(serializers.Serializer[dict[str, bool]]):
    is_active = serializers.BooleanField()


class AdminUserList(generics.ListAPIView[User]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = AdminUserSerializer

    def get_queryset(self) -> QuerySet[User]:
        qs = User.objects.prefetch_related("memberships").order_by("-date_joined")
        q = self.request.query_params.get("q", "").strip()
        if q:
            digits = "".join(c for c in q if c.isdigit())
            cond = Q(name_normalized__contains=normalize_arabic(q))
            if len(digits) >= 4:
                cond |= Q(phone__contains=digits)
            qs = qs.filter(cond)
        return qs


class AdminUserActive(APIView):
    permission_classes = [IsPlatformAdmin]

    @extend_schema(request=ActiveSerializer, responses={200: AdminUserSerializer})
    def patch(self, request: Request, pk: int) -> Response:
        serializer = ActiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = get_object_or_404(User, pk=pk)
        if user.pk == request.user.pk:
            return Response({"detail": "لا يمكنك إيقاف حسابك"}, status=400)
        user.is_active = serializer.validated_data["is_active"]
        user.save(update_fields=["is_active"])
        action = (
            AuditLog.Action.USER_ACTIVATED if user.is_active else AuditLog.Action.USER_DEACTIVATED
        )
        record(action, request=request, target=user)
        return Response(AdminUserSerializer(user).data)
