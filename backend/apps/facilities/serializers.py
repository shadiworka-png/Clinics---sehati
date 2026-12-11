from typing import Any

from rest_framework import serializers

from .models import District, Facility, FacilityLicense, FacilityReview, Service, Specialty


class DistrictSerializer(serializers.ModelSerializer[District]):
    class Meta:
        model = District
        fields = ("id", "name", "governorate")


class SpecialtySerializer(serializers.ModelSerializer[Specialty]):
    class Meta:
        model = Specialty
        fields = ("id", "name")


class LicenseSerializer(serializers.ModelSerializer[FacilityLicense]):
    class Meta:
        model = FacilityLicense
        fields = ("id", "original_name", "content_type", "size", "uploaded_at")


class LicenseUploadSerializer(serializers.Serializer[dict[str, Any]]):
    file = serializers.FileField()


class ReviewSerializer(serializers.ModelSerializer[FacilityReview]):
    class Meta:
        model = FacilityReview
        fields = ("id", "decision", "message", "created_at")


class FacilitySerializer(serializers.ModelSerializer[Facility]):
    district_name = serializers.CharField(source="district.name", read_only=True)
    latest_review = serializers.SerializerMethodField()

    class Meta:
        model = Facility
        fields = (
            "id",
            "kind",
            "name",
            "district",
            "district_name",
            "address",
            "landmark",
            "phone",
            "description",
            "status",
            "created_at",
            "approved_at",
            "latest_review",
        )
        read_only_fields = ("status", "created_at", "approved_at")

    def get_latest_review(self, obj: Facility) -> dict[str, Any] | None:
        review = obj.reviews.first()
        return ReviewSerializer(review).data if review else None

    def validate_kind(self, value: str) -> str:
        if self.instance is not None and value != self.instance.kind:
            raise serializers.ValidationError("لا يمكن تغيير نوع المنشأة بعد التسجيل")
        return value


class AdminFacilitySerializer(FacilitySerializer):
    licenses = LicenseSerializer(many=True, read_only=True)
    reviews = ReviewSerializer(many=True, read_only=True)
    owner_phone = serializers.CharField(source="created_by.phone", read_only=True)
    owner_name = serializers.CharField(source="created_by.full_name", read_only=True)

    class Meta(FacilitySerializer.Meta):
        fields: tuple[str, ...] = (  # type: ignore[assignment]
            *FacilitySerializer.Meta.fields,
            "licenses",
            "reviews",
            "owner_phone",
            "owner_name",
        )


class ReviewDecisionSerializer(serializers.Serializer[dict[str, Any]]):
    message = serializers.CharField(max_length=1000, required=False, allow_blank=True)


class ServiceSerializer(serializers.ModelSerializer[Service]):
    class Meta:
        model = Service
        fields = ("id", "name", "specialty", "price_yer", "duration_minutes", "is_active")

    def validate_name(self, value: str) -> str:
        facility = self.context["facility"]
        qs = Service.objects.filter(facility=facility, name=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("توجد خدمة بنفس الاسم")
        return value
