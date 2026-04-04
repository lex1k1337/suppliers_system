# Generated manually to bootstrap initial schema.
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Supplier",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(db_index=True, max_length=255)),
                ("address", models.CharField(max_length=255)),
                ("phone", models.CharField(max_length=32)),
            ],
            options={
                "db_table": "supplier",
                "ordering": ["id"],
            },
        ),
        migrations.CreateModel(
            name="Part",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("article", models.CharField(max_length=64, unique=True)),
                ("name", models.CharField(max_length=255)),
                ("note", models.TextField(blank=True)),
            ],
            options={
                "db_table": "part",
                "ordering": ["id"],
            },
        ),
        migrations.CreateModel(
            name="SupplierPart",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("part", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="supplier_parts", to="suppliers.part")),
                ("supplier", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="supplier_parts", to="suppliers.supplier")),
            ],
            options={
                "db_table": "supplier_part",
                "ordering": ["id"],
            },
        ),
        migrations.CreateModel(
            name="PriceHistory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("date_start", models.DateField()),
                ("price", models.DecimalField(decimal_places=2, max_digits=12)),
                ("supplier_part", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="prices", to="suppliers.supplierpart")),
            ],
            options={
                "db_table": "price_history",
                "ordering": ["id"],
            },
        ),
        migrations.AddConstraint(
            model_name="supplierpart",
            constraint=models.UniqueConstraint(fields=("supplier", "part"), name="uq_supplier_part_supplier_part"),
        ),
    ]
