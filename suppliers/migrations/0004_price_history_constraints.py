from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    """
    Миграция добавляет ограничения в таблицу price_history:
    1) уникальность (supplier_part, date_start),
    2) check на price > 0.
    """

    dependencies = [
        ("suppliers", "0003_case_insensitive_unique_constraints"),
    ]

    operations = [
        # Запрещаем дубли дат для одной и той же пары supplier-part.
        migrations.AddConstraint(
            model_name="pricehistory",
            constraint=models.UniqueConstraint(
                fields=("supplier_part", "date_start"),
                name="uq_price_history_supplier_part_date_start",
            ),
        ),
        # Запрещаем нулевые и отрицательные цены.
        migrations.AddConstraint(
            model_name="pricehistory",
            constraint=models.CheckConstraint(
                condition=Q(price__gt=0),
                name="ck_price_history_price_gt_0",
            ),
        ),
    ]
