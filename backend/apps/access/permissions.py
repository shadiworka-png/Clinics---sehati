"""Server-side access control (SPEC §2, §4.1).

Every facility-scoped view names the roles allowed per HTTP method. Access is granted only by an
active membership in *that* facility, looked up on the server; nothing from the client is trusted.
Owners and platform admins must also hold a token that passed the second factor.
"""

from collections.abc import Collection, Mapping
from typing import TYPE_CHECKING, Any

from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.facilities.models import Facility
from apps.staff.models import Role, StaffMembership


class MFARequired(PermissionDenied):
    default_detail = "يلزم تفعيل التحقق الثنائي لهذا الإجراء"
    default_code = "mfa_required"


def token_has_mfa(request: Request) -> bool:
    token = request.auth
    if token is None:
        return False
    try:
        return bool(token.get("mfa", False))  # type: ignore[union-attr]
    except AttributeError:
        return False


def require_mfa(request: Request) -> None:
    if not token_has_mfa(request):
        raise MFARequired()


def active_roles(user: Any, facility: Facility) -> set[str]:
    if not getattr(user, "is_authenticated", False):
        return set()
    return set(
        StaffMembership.objects.filter(user=user, facility=facility, is_active=True).values_list(
            "role", flat=True
        )
    )


class IsPlatformAdmin(BasePermission):
    """Platform admin with a second-factor token."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not (user and user.is_authenticated and getattr(user, "is_platform_admin", False)):
            return False
        require_mfa(request)
        return True


class HasMFAToken(BasePermission):
    """Authenticated with a token that passed the second factor."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        if not (request.user and request.user.is_authenticated):
            return False
        require_mfa(request)
        return True


class FacilityRolePermission(BasePermission):
    """Checks `view.facility_roles[METHOD]` against the user's roles in the URL's facility.

    Views also set `require_approved` (default True): staff actions only work in approved
    facilities. Owners can still manage their profile and licenses while under review.
    """

    def has_permission(self, request: Request, view: APIView) -> bool:
        if not (request.user and request.user.is_authenticated):
            return False
        facility = get_facility(view)
        roles_by_method: Mapping[str, Collection[str]] = view.facility_roles  # type: ignore[attr-defined]
        allowed = set(roles_by_method.get(request.method or "", ()))
        roles = active_roles(request.user, facility)
        granted = roles & allowed
        if not granted:
            return False
        if Role.OWNER in granted:
            require_mfa(request)
        if getattr(view, "require_approved", True) and not facility.is_approved:
            return False
        view.request_roles = roles  # type: ignore[attr-defined]
        return True


def get_facility(view: APIView) -> Facility:
    cached: Facility | None = getattr(view, "_facility", None)
    if cached is None:
        cached = get_object_or_404(Facility, pk=view.kwargs["facility_pk"])
        view._facility = cached  # type: ignore[attr-defined]
    return cached


def current_user(request: Request) -> "User":
    """The signed-in user, typed. Only call behind a permission that requires authentication."""
    from apps.accounts.models import User

    user = request.user
    if not isinstance(user, User):
        raise PermissionDenied()
    return user


if TYPE_CHECKING:
    from apps.accounts.models import User
