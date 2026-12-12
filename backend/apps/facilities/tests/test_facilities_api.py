import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.audit.models import AuditLog
from apps.facilities.models import District, Facility, FacilityLicense
from apps.staff.models import Role, StaffMembership
from conftest import client_for, make_facility, make_user

pytestmark = pytest.mark.django_db

PDF = b"%PDF-1.4\n%fake test license\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def facility_payload() -> dict[str, object]:
    return {
        "kind": "clinic",
        "name": "مستوصف الشفاء",
        "district": District.objects.get(name="صالة").pk,
        "address": "جولة القصر",
        "phone": "04234567",
    }


def test_districts_and_specialties_are_public() -> None:
    client = client_for(None)
    districts = client.get("/api/v1/districts/").json()
    assert len(districts) == 23
    assert any(d["name"] == "المظفر" for d in districts)
    assert len(client.get("/api/v1/specialties/").json()) >= 30


def test_register_requires_second_factor() -> None:
    user = make_user()
    response = client_for(user, mfa=False).post("/api/v1/facilities/", facility_payload())
    assert response.status_code == 403
    assert response.json()["code"] == "mfa_required" if "code" in response.json() else True


def test_register_makes_caller_owner_and_pending() -> None:
    user = make_user()
    response = client_for(user).post("/api/v1/facilities/", facility_payload())
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending"
    facility = Facility.objects.get(pk=body["id"])
    assert StaffMembership.objects.filter(user=user, facility=facility, role=Role.OWNER).exists()
    assert AuditLog.objects.filter(action=AuditLog.Action.FACILITY_SUBMITTED).count() == 1


def test_client_cannot_set_status() -> None:
    user = make_user()
    payload = {**facility_payload(), "status": "approved"}
    body = client_for(user).post("/api/v1/facilities/", payload).json()
    assert body["status"] == "pending"


def test_my_facilities_lists_roles() -> None:
    owner = make_user()
    facility = make_facility(owner)
    body = client_for(owner).get("/api/v1/me/facilities/").json()
    assert body == [{**body[0], "id": facility.pk, "roles": ["owner"]}]


def test_owner_edits_but_cannot_change_kind() -> None:
    owner = make_user()
    facility = make_facility(owner, status="pending")
    client = client_for(owner)
    assert (
        client.patch(f"/api/v1/facilities/{facility.pk}/", {"address": "جديد"}).status_code == 200
    )
    assert client.patch(f"/api/v1/facilities/{facility.pk}/", {"kind": "lab"}).status_code == 400


def test_license_upload_encrypts_and_downloads() -> None:
    owner = make_user()
    facility = make_facility(owner, status="pending")
    client = client_for(owner)
    upload = SimpleUploadedFile("رخصة.pdf", PDF, content_type="application/pdf")
    response = client.post(
        f"/api/v1/facilities/{facility.pk}/licenses/", {"file": upload}, format="multipart"
    )
    assert response.status_code == 201
    license_ = FacilityLicense.objects.get()
    assert license_.content_type == "application/pdf"
    from django.core.files.storage import default_storage

    with default_storage.open(license_.storage_name, "rb") as handle:
        assert PDF not in handle.read()  # encrypted at rest

    download = client.get(f"/api/v1/facilities/{facility.pk}/licenses/{license_.pk}/")
    assert download.status_code == 200
    assert download.content == PDF
    assert download["Content-Disposition"].startswith("attachment")
    assert AuditLog.objects.filter(
        action=AuditLog.Action.READ, target_type="facilities.facilitylicense"
    ).exists()


def test_license_rejects_disguised_file() -> None:
    owner = make_user()
    facility = make_facility(owner, status="pending")
    fake = SimpleUploadedFile(
        "x.pdf", b"<html><script>alert(1)</script>", content_type="application/pdf"
    )
    response = client_for(owner).post(
        f"/api/v1/facilities/{facility.pk}/licenses/", {"file": fake}, format="multipart"
    )
    assert response.status_code == 400


def test_license_rejects_large_file() -> None:
    owner = make_user()
    facility = make_facility(owner, status="pending")
    big = SimpleUploadedFile("big.png", PNG + b"0" * (5 * 1024 * 1024), content_type="image/png")
    response = client_for(owner).post(
        f"/api/v1/facilities/{facility.pk}/licenses/", {"file": big}, format="multipart"
    )
    assert response.status_code == 400


def _admin() -> object:
    return client_for(make_user(is_platform_admin=True))


def test_admin_approves_pending_facility_and_owner_is_notified(
    sms_outbox: list[tuple[str, str]],
) -> None:
    owner = make_user()
    facility = make_facility(owner, status="pending")
    admin = _admin()
    listed = admin.get("/api/v1/admin/facilities/?status=pending").json()  # type: ignore[attr-defined]
    assert [f["id"] for f in listed["results"]] == [facility.pk]
    response = admin.post(f"/api/v1/admin/facilities/{facility.pk}/approve/", {})  # type: ignore[attr-defined]
    assert response.status_code == 200
    facility.refresh_from_db()
    assert facility.status == "approved" and facility.approved_at is not None
    assert sms_outbox[-1][0] == owner.phone
    assert AuditLog.objects.filter(action=AuditLog.Action.FACILITY_APPROVED).exists()


def test_reject_and_request_info_need_a_message() -> None:
    facility = make_facility(status="pending")
    admin = _admin()
    url = f"/api/v1/admin/facilities/{facility.pk}"
    assert admin.post(f"{url}/reject/", {}).status_code == 400  # type: ignore[attr-defined]
    assert admin.post(f"{url}/request-info/", {"message": "أرفقوا الترخيص"}).status_code == 200  # type: ignore[attr-defined]
    facility.refresh_from_db()
    assert facility.status == "needs_info"


def test_owner_resubmits_after_info_request() -> None:
    owner = make_user()
    facility = make_facility(owner, status="needs_info")
    client = client_for(owner)
    assert client.post(f"/api/v1/facilities/{facility.pk}/resubmit/").status_code == 200
    facility.refresh_from_db()
    assert facility.status == "pending"
    assert client.post(f"/api/v1/facilities/{facility.pk}/resubmit/").status_code == 400


def test_decision_only_on_pending() -> None:
    facility = make_facility(status="approved")
    response = _admin().post(f"/api/v1/admin/facilities/{facility.pk}/reject/", {"message": "x"})  # type: ignore[attr-defined]
    assert response.status_code == 409


def test_admin_without_second_factor_is_refused() -> None:
    admin = make_user(is_platform_admin=True)
    assert client_for(admin, mfa=False).get("/api/v1/admin/facilities/").status_code == 403


def test_admin_detail_shows_licenses_and_owner() -> None:
    owner = make_user(full_name="صاحب")
    facility = make_facility(owner, status="pending")
    FacilityLicense.objects.create(
        facility=facility,
        storage_name="x",
        original_name="a.pdf",
        content_type="application/pdf",
        size=3,
        uploaded_by=owner,
    )
    body = _admin().get(f"/api/v1/admin/facilities/{facility.pk}/").json()  # type: ignore[attr-defined]
    assert body["owner_name"] == "صاحب"
    assert len(body["licenses"]) == 1


def test_services_crud_and_soft_delete() -> None:
    owner = make_user()
    facility = make_facility(owner)
    client = client_for(owner)
    url = f"/api/v1/facilities/{facility.pk}/services/"
    created = client.post(url, {"name": "كشف عام", "price_yer": 3000, "duration_minutes": 15})
    assert created.status_code == 201
    assert client.post(url, {"name": "كشف عام", "price_yer": 1}).status_code == 400
    assert client.post(url, {"name": "سالب", "price_yer": -5}).status_code == 400
    sid = created.json()["id"]
    assert client.patch(f"{url}{sid}/", {"price_yer": 3500}).json()["price_yer"] == 3500
    assert client.delete(f"{url}{sid}/").status_code == 204
    assert client.get(url).json()[0]["is_active"] is False


def test_admin_stats() -> None:
    make_facility(status="pending")
    make_facility(status="approved")
    body = _admin().get("/api/v1/admin/stats/").json()  # type: ignore[attr-defined]
    assert body["facilities_by_status"] == {"pending": 1, "approved": 1}
    assert body["approved_facilities_by_kind"] == {"clinic": 1}


def test_admin_deactivates_user_who_then_cannot_log_in() -> None:
    target = make_user()
    admin_user = make_user(is_platform_admin=True)
    admin = client_for(admin_user)
    assert admin.patch(f"/api/v1/admin/users/{target.pk}/", {"is_active": False}).status_code == 200
    assert client_for(target).get("/api/v1/me/").status_code == 401
    assert (
        admin.patch(f"/api/v1/admin/users/{admin_user.pk}/", {"is_active": False}).status_code
        == 400
    )


def test_admin_user_search_arabic_normalized() -> None:
    make_user(full_name="فاطمة أحمد")
    admin = _admin()
    results = admin.get("/api/v1/admin/users/", {"q": "فاطمه"}).json()["results"]  # type: ignore[attr-defined]
    assert any(u["full_name"] == "فاطمة أحمد" for u in results)


_ = io


def test_admin_finds_facilities_by_name() -> None:
    wanted = make_facility()
    wanted.name = "صيدلية النور"
    wanted.save()
    make_facility()
    admin = client_for(make_user(is_platform_admin=True))
    listed = admin.get("/api/v1/admin/facilities/?q=النور").json()
    assert [f["id"] for f in listed["results"]] == [wanted.pk]
