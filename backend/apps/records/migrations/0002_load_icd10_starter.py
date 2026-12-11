"""Load the ICD-10 starter list (apps/records/data/icd10_starter.tsv). Existing codes are kept."""

from pathlib import Path
from typing import Any

from django.db import migrations

DATA = Path(__file__).resolve().parent.parent / "data" / "icd10_starter.tsv"


def load(apps: Any, schema_editor: Any) -> None:
    from apps.records.icd10 import load_rows, read_tsv

    load_rows(apps.get_model("records", "Icd10Code"), read_tsv(DATA.read_text(encoding="utf-8")))


class Migration(migrations.Migration):
    dependencies = [("records", "0001_initial")]

    operations = [migrations.RunPython(load, migrations.RunPython.noop)]
