from django.core.validators import RegexValidator
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("suppliers", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="supplier",
            name="name",
            field=models.CharField(db_index=True, max_length=255, unique=True),
        ),
        migrations.AlterField(
            model_name="supplier",
            name="phone",
            field=models.CharField(
                max_length=12,
                validators=[
                    RegexValidator(
                        message=(
                            "Phone must contain only digits, spaces, +, -, "
                            "parentheses and be 5-12 chars long."
                        ),
                        regex=r"^\+?[0-9()\-\s]{5,12}$",
                    )
                ],
            ),
        ),
    ]
