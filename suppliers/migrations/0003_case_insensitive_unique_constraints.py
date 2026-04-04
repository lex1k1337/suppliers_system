from django.db import migrations, models
from django.db.models.functions import Lower


class Migration(migrations.Migration):
    dependencies = [
        ("suppliers", "0002_supplier_name_unique_phone_len_12"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="supplier",
            constraint=models.UniqueConstraint(
                Lower("name"),
                name="uq_supplier_name_ci",
            ),
        ),
        migrations.AddConstraint(
            model_name="part",
            constraint=models.UniqueConstraint(
                Lower("article"),
                name="uq_part_article_ci",
            ),
        ),
    ]
