from typing import Any

from django.db import migrations

from apps.core.text import normalize_arabic

# The 23 districts (مديريات) of Taiz Governorate.
TAIZ_DISTRICTS = [
    "المظفر",
    "القاهرة",
    "صالة",
    "التعزية",
    "صبر الموادم",
    "المسراخ",
    "مشرعة وحدنان",
    "جبل حبشي",
    "المعافر",
    "المواسط",
    "الشمايتين",
    "الصلو",
    "حيفان",
    "سامع",
    "دمنة خدير",
    "ماوية",
    "شرعب السلام",
    "شرعب الرونة",
    "مقبنة",
    "الوازعية",
    "موزع",
    "المخا",
    "ذباب",
]

SPECIALTIES = [
    "طب عام",
    "طب الأسرة",
    "طب الأطفال",
    "النساء والولادة",
    "الباطنية",
    "القلب والأوعية الدموية",
    "الجهاز الهضمي والكبد",
    "الكلى",
    "المسالك البولية",
    "الغدد الصماء والسكري",
    "الصدرية والجهاز التنفسي",
    "الأعصاب",
    "الطب النفسي",
    "الجلدية",
    "العيون",
    "الأنف والأذن والحنجرة",
    "العظام",
    "الجراحة العامة",
    "جراحة المخ والأعصاب",
    "جراحة الأطفال",
    "جراحة التجميل",
    "الأورام",
    "أمراض الدم",
    "الروماتيزم",
    "الأمراض المعدية",
    "التغذية العلاجية",
    "العلاج الطبيعي",
    "طب الأسنان",
    "تقويم الأسنان",
    "الأشعة",
    "التخدير",
    "الطوارئ",
]


def seed(apps: Any, schema_editor: Any) -> None:
    district = apps.get_model("facilities", "District")
    specialty = apps.get_model("facilities", "Specialty")
    for name in TAIZ_DISTRICTS:
        district.objects.get_or_create(name=name, defaults={"governorate": "تعز"})
    for name in SPECIALTIES:
        specialty.objects.get_or_create(
            name=name, defaults={"name_normalized": normalize_arabic(name)}
        )


class Migration(migrations.Migration):
    dependencies = [("facilities", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
