import re

from django.utils import timezone
from rest_framework import serializers

from . import visits
from .models import (
    Addendum,
    Attachment,
    Consent,
    ConsentRequest,
    Diagnosis,
    EmergencyAccess,
    Icd10Code,
    MedicalProfile,
    Visit,
    VisitTemplate,
)


class Icd10Serializer(serializers.ModelSerializer[Icd10Code]):
    class Meta:
        model = Icd10Code
        fields = ("id", "code", "label_ar", "label_en", "is_active")
        read_only_fields = ("id",)

    def validate_code(self, value: str) -> str:
        code = value.strip().upper()
        # A letter, two digits, optionally a dot and one or two more characters (WHO ICD-10).
        if not re.fullmatch(r"[A-Z][0-9]{2}(\.[0-9A-Z]{1,2})?", code):
            raise serializers.ValidationError("رمز ICD-10 غير صحيح، مثال: J06.9")
        return code


def _doctor(membership: object) -> dict[str, object] | None:
    if membership is None:
        return None
    return {"id": membership.pk, "full_name": membership.user.full_name}  # type: ignore[attr-defined]


class ConsentSerializer(serializers.ModelSerializer[Consent]):
    patient = serializers.SerializerMethodField()
    facility = serializers.SerializerMethodField()
    doctor = serializers.SerializerMethodField()
    active = serializers.SerializerMethodField()

    class Meta:
        model = Consent
        fields = (
            "id",
            "patient",
            "facility",
            "doctor",
            "method",
            "starts_at",
            "ends_at",
            "revoked_at",
            "active",
        )
        read_only_fields = fields

    def get_patient(self, obj: Consent) -> dict[str, object]:
        return {"id": obj.patient_id, "full_name": obj.patient.full_name}

    def get_facility(self, obj: Consent) -> dict[str, object]:
        return {"id": obj.facility_id, "name": obj.facility.name}

    def get_doctor(self, obj: Consent) -> dict[str, object] | None:
        return _doctor(obj.doctor)

    def get_active(self, obj: Consent) -> bool:
        now = timezone.now()
        return obj.revoked_at is None and (obj.ends_at is None or obj.ends_at > now)


class GrantSerializer(serializers.Serializer[dict[str, object]]):
    patient = serializers.IntegerField(required=False, allow_null=True)
    facility = serializers.IntegerField()
    doctor = serializers.IntegerField(required=False, allow_null=True)
    duration = serializers.ChoiceField(
        choices=ConsentRequest.Duration.choices, default=ConsentRequest.Duration.UNTIL_REVOKED
    )
    method = serializers.ChoiceField(
        choices=[Consent.Method.APP, Consent.Method.WEB], default=Consent.Method.WEB
    )


class AnswerSerializer(serializers.Serializer[dict[str, object]]):
    method = serializers.ChoiceField(
        choices=[Consent.Method.APP, Consent.Method.WEB], default=Consent.Method.WEB
    )


class ConsentRequestSerializer(serializers.ModelSerializer[ConsentRequest]):
    patient = serializers.SerializerMethodField()
    facility = serializers.SerializerMethodField()
    doctor = serializers.SerializerMethodField()

    class Meta:
        model = ConsentRequest
        fields = (
            "id",
            "patient",
            "facility",
            "doctor",
            "scope",
            "duration",
            "status",
            "expires_at",
            "created_at",
        )
        read_only_fields = fields

    def get_patient(self, obj: ConsentRequest) -> dict[str, object]:
        return {"id": obj.patient_id, "full_name": obj.patient.full_name}

    def get_facility(self, obj: ConsentRequest) -> dict[str, object]:
        return {"id": obj.facility_id, "name": obj.facility.name}

    def get_doctor(self, obj: ConsentRequest) -> dict[str, object] | None:
        return _doctor(obj.doctor)


class RequestAccessSerializer(serializers.Serializer[dict[str, object]]):
    scope = serializers.ChoiceField(
        choices=ConsentRequest.Scope.choices, default=ConsentRequest.Scope.FACILITY
    )
    duration = serializers.ChoiceField(
        choices=ConsentRequest.Duration.choices, default=ConsentRequest.Duration.UNTIL_REVOKED
    )


class VerifyCodeSerializer(serializers.Serializer[dict[str, object]]):
    code = serializers.RegexField(r"^\s*\d{6}\s*$", error_messages={"invalid": "الرمز 6 أرقام"})


# --- Visits, profile, templates --------------------------------------------------------------


class MedicalProfileSerializer(serializers.ModelSerializer[MedicalProfile]):
    class Meta:
        model = MedicalProfile
        fields = ("blood_type", "chronic_conditions", "allergies", "medications", "updated_at")
        read_only_fields = ("updated_at",)


class DiagnosisSerializer(serializers.ModelSerializer[Diagnosis]):
    code = serializers.CharField(source="code.code")
    label_ar = serializers.CharField(source="code.label_ar")
    label_en = serializers.CharField(source="code.label_en")

    class Meta:
        model = Diagnosis
        fields = ("code", "label_ar", "label_en", "is_primary", "note")


class AddendumSerializer(serializers.ModelSerializer[Addendum]):
    doctor = serializers.SerializerMethodField()

    class Meta:
        model = Addendum
        fields = ("id", "text", "doctor", "created_at")

    def get_doctor(self, obj: Addendum) -> dict[str, object] | None:
        return _doctor(obj.doctor)


class VisitSerializer(serializers.ModelSerializer[Visit]):
    """A visit as the patient or an allowed doctor reads it. `editable` is for the reader."""

    facility = serializers.SerializerMethodField()
    doctor = serializers.SerializerMethodField()
    diagnoses = DiagnosisSerializer(many=True, read_only=True)
    addenda = AddendumSerializer(many=True, read_only=True)
    edited = serializers.SerializerMethodField()
    editable = serializers.SerializerMethodField()

    class Meta:
        model = Visit
        fields = (
            "id",
            "visit_date",
            "facility",
            "doctor",
            "complaint",
            "examination",
            "plan",
            "follow_up_date",
            "diagnoses",
            "addenda",
            "created_at",
            "updated_at",
            "edited",
            "editable",
        )

    def get_facility(self, obj: Visit) -> dict[str, object]:
        return {"id": obj.facility_id, "name": obj.facility.name}

    def get_doctor(self, obj: Visit) -> dict[str, object] | None:
        return _doctor(obj.doctor)

    def get_edited(self, obj: Visit) -> bool:
        return obj.edit_count > 0

    def get_editable(self, obj: Visit) -> bool:
        user = self.context.get("user")
        return user is not None and visits.can_edit(obj, user)


class DiagnosisInputSerializer(serializers.Serializer[dict[str, object]]):
    code = serializers.CharField(max_length=10)
    is_primary = serializers.BooleanField(default=False)
    note = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)


class VisitWriteSerializer(serializers.Serializer[dict[str, object]]):
    complaint = serializers.CharField(required=False, allow_blank=True, max_length=5000)
    examination = serializers.CharField(required=False, allow_blank=True, max_length=5000)
    plan = serializers.CharField(required=False, allow_blank=True, max_length=5000)
    follow_up_date = serializers.DateField(required=False, allow_null=True)
    diagnoses = DiagnosisInputSerializer(many=True, required=False)
    finish_appointment = serializers.BooleanField(required=False, default=False)

    def validate_follow_up_date(self, value: object) -> object:
        if value is not None and value <= timezone.localdate():  # type: ignore[operator]
            raise serializers.ValidationError("موعد المراجعة يجب أن يكون بعد اليوم")
        return value

    def diagnosis_inputs(self) -> list[visits.DiagnosisInput] | None:
        items = self.validated_data.get("diagnoses")
        if items is None:
            return None
        return [
            visits.DiagnosisInput(
                code=str(i["code"]),
                is_primary=bool(i.get("is_primary", False)),
                note=str(i.get("note", "")),
            )
            for i in items
        ]

    def texts(self) -> dict[str, str]:
        return {
            f: str(self.validated_data[f]) for f in visits.TEXT_FIELDS if f in self.validated_data
        }


class AddendumWriteSerializer(serializers.Serializer[dict[str, object]]):
    text = serializers.CharField(max_length=5000)


class VisitTemplateSerializer(serializers.ModelSerializer[VisitTemplate]):
    class Meta:
        model = VisitTemplate
        fields = ("id", "name", "complaint", "examination", "plan", "updated_at")
        read_only_fields = ("id", "updated_at")

    def validate_name(self, value: str) -> str:
        owner = self.context["user"]
        qs = VisitTemplate.objects.filter(owner=owner, name=value.strip())
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("لديك قالب بهذا الاسم")
        return value.strip()


class AttachmentSerializer(serializers.ModelSerializer[Attachment]):
    uploaded_by = serializers.SerializerMethodField()
    facility = serializers.SerializerMethodField()

    class Meta:
        model = Attachment
        fields = (
            "id",
            "title",
            "content_type",
            "size",
            "visit",
            "facility",
            "by_patient",
            "uploaded_by",
            "created_at",
        )

    def get_uploaded_by(self, obj: Attachment) -> str:
        return obj.uploaded_by.full_name

    def get_facility(self, obj: Attachment) -> dict[str, object] | None:
        if obj.facility is None:
            return None
        return {"id": obj.facility_id, "name": obj.facility.name}


class AttachmentUploadSerializer(serializers.Serializer[dict[str, object]]):
    file = serializers.FileField()
    title = serializers.CharField(max_length=200)
    visit = serializers.IntegerField(required=False, allow_null=True)


class EmergencyOpenSerializer(serializers.Serializer[dict[str, object]]):
    reason = serializers.CharField(max_length=1000)


class EmergencyAccessSerializer(serializers.ModelSerializer[EmergencyAccess]):
    """For the doctor who opened it and for the admin reviewer."""

    doctor = serializers.SerializerMethodField()
    facility = serializers.SerializerMethodField()
    reviewed_by = serializers.SerializerMethodField()

    class Meta:
        model = EmergencyAccess
        fields = (
            "id",
            "patient",
            "facility",
            "doctor",
            "reason",
            "starts_at",
            "ends_at",
            "review",
            "review_note",
            "reviewed_by",
            "reviewed_at",
        )
        read_only_fields = fields

    def get_doctor(self, obj: EmergencyAccess) -> dict[str, object] | None:
        return _doctor(obj.doctor)

    def get_facility(self, obj: EmergencyAccess) -> dict[str, object]:
        return {"id": obj.facility_id, "name": obj.facility.name}

    def get_reviewed_by(self, obj: EmergencyAccess) -> str | None:
        return obj.reviewed_by.full_name if obj.reviewed_by else None


class OwnerEmergencySerializer(EmergencyAccessSerializer):
    """What a facility owner sees: the outcome, never the reason or the patient."""

    class Meta(EmergencyAccessSerializer.Meta):
        fields: tuple[str, ...] = (  # type: ignore[assignment]
            "id",
            "doctor",
            "starts_at",
            "review",
            "review_note",
            "reviewed_at",
        )
        read_only_fields = fields  # type: ignore[assignment]


class EmergencyReviewSerializer(serializers.Serializer[dict[str, object]]):
    outcome = serializers.ChoiceField(
        choices=[EmergencyAccess.Review.JUSTIFIED, EmergencyAccess.Review.NOT_JUSTIFIED]
    )
    note = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)
