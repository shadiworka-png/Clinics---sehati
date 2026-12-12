"""Load the lab test starter list (apps/labs/data/lab_tests_starter.tsv). Existing tests are kept."""

from pathlib import Path
from typing import Any

from django.db import migrations

DATA = Path(__file__).resolve().parent.parent / "data" / "lab_tests_starter.tsv"


def load(apps: Any, schema_editor: Any) -> None:
    from apps.labs.catalog import load_rows, read_tsv

    load_rows(apps.get_model("labs", "LabTest"), read_tsv(DATA.read_text(encoding="utf-8")))


class Migration(migrations.Migration):
    dependencies = [("labs", "0001_initial")]

    operations = [migrations.RunPython(load, migrations.RunPython.noop)]
