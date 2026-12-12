"""Load the drug starter list (apps/pharmacy/data/drugs_starter.tsv). Existing drugs are kept."""

from pathlib import Path
from typing import Any

from django.db import migrations

DATA = Path(__file__).resolve().parent.parent / "data" / "drugs_starter.tsv"


def load(apps: Any, schema_editor: Any) -> None:
    from apps.pharmacy.catalog import load_rows, read_tsv

    load_rows(apps.get_model("pharmacy", "Drug"), read_tsv(DATA.read_text(encoding="utf-8")))


class Migration(migrations.Migration):
    dependencies = [("pharmacy", "0001_initial")]

    operations = [migrations.RunPython(load, migrations.RunPython.noop)]
