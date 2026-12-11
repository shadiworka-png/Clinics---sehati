import re

from rest_framework import serializers

from .models import Icd10Code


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
