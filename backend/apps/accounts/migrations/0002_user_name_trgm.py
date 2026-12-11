from django.contrib.postgres.indexes import GinIndex
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial"), ("facilities", "0003_trigram_search")]

    operations = [
        migrations.AddIndex(
            model_name="user",
            index=GinIndex(
                fields=["name_normalized"], name="user_name_trgm", opclasses=["gin_trgm_ops"]
            ),
        ),
    ]
