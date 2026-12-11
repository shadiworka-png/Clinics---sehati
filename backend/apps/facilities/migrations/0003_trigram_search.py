from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.operations import TrigramExtension
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("facilities", "0002_seed_districts_specialties"), ("accounts", "0001_initial")]

    operations = [
        TrigramExtension(),
        migrations.AddIndex(
            model_name="facility",
            index=GinIndex(
                fields=["name_normalized"], name="facility_name_trgm", opclasses=["gin_trgm_ops"]
            ),
        ),
        migrations.AddIndex(
            model_name="specialty",
            index=GinIndex(
                fields=["name_normalized"], name="specialty_name_trgm", opclasses=["gin_trgm_ops"]
            ),
        ),
    ]
