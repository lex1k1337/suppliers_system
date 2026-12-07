"""
Модели предметной области:
- Supplier: поставщик
- Part: деталь
- SupplierPart: связь поставщик-деталь (кто какие детали поставляет)
- PriceHistory: история цен по связи SupplierPart
- Purchase: поставка деталей от поставщика

Важные принципы:
- ограничения уникальности дублируются на уровне БД;
- бизнес-правила (например price > 0) фиксируются CheckConstraint;
- related_name задан для удобной навигации в ORM.
"""

from django.db import models
from django.core.validators import RegexValidator
from django.db.models import Q
from django.db.models.functions import Lower


# Базовый валидатор формата телефона - только цифры, +, -, (), пробелы
phone_validator = RegexValidator(
    regex=r"^\+?[0-9()\-\s]{5,12}$",
    message="Телефон должен содержать только цифры, пробелы, +, -, скобки (от 5 до 12 символов).",
)


class Supplier(models.Model):
    """Поставщик."""

    # Имя уникальное. db_index ускоряет поиск/фильтрацию.
    name = models.CharField(max_length=255, db_index=True, unique=True)
    address = models.CharField(max_length=255)
    phone = models.CharField(max_length=12, validators=[phone_validator])

    class Meta:
        # Явное имя таблицы в БД.
        db_table = "supplier"
        ordering = ["id"]
        # Регистронезависимая уникальность имени (ABC == abc).
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="uq_supplier_name_ci",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class Part(models.Model):
    """Деталь."""

    # article уникален на уровне столбца.
    article = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=255)
    note = models.TextField(blank=True)

    class Meta:
        db_table = "part"
        ordering = ["id"]
        # Дополнительная регистронезависимая уникальность артикула.
        constraints = [
            models.UniqueConstraint(
                Lower("article"),
                name="uq_part_article_ci",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.article} - {self.name}"


class SupplierPart(models.Model):
    """
    Связующая сущность many-to-many между Supplier и Part.
    Одна строка = "этот поставщик поставляет эту деталь".
    """

    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.CASCADE,
        related_name="supplier_parts",
    )
    part = models.ForeignKey(
        Part,
        on_delete=models.CASCADE,
        related_name="supplier_parts",
    )

    class Meta:
        db_table = "supplier_part"
        # Запрещаем дубликаты пар supplier+part.
        constraints = [
            models.UniqueConstraint(
                fields=["supplier", "part"],
                name="uq_supplier_part_supplier_part",
            )
        ]
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.supplier} -> {self.part}"


class PriceHistory(models.Model):
    """
    История цен для конкретной пары SupplierPart.
    На одну дату для одной пары допускается только одна запись.
    """

    supplier_part = models.ForeignKey(
        SupplierPart,
        on_delete=models.CASCADE,
        related_name="prices",
    )
    date_start = models.DateField()
    price = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "price_history"
        ordering = ["-date_start", "-id"]
        verbose_name = "Price history"
        verbose_name_plural = "Price histories"
        # 1) Уникальность даты внутри пары supplier_part.
        # 2) Цена строго больше нуля.
        constraints = [
            models.UniqueConstraint(
                fields=["supplier_part", "date_start"],
                name="uq_price_history_supplier_part_date_start",
            ),
            models.CheckConstraint(
                condition=Q(price__gt=0),
                name="ck_price_history_price_gt_0",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.supplier_part} ({self.date_start}): {self.price}"



class Purchase(models.Model):
    """
    Поставка деталей от поставщика.
    Хранит информацию о конкретной поставке с автоматически определенной ценой.
    """

    supplier_part = models.ForeignKey(
        SupplierPart,
        on_delete=models.CASCADE,
        related_name="purchases",
    )
    purchase_date = models.DateField()
    quantity = models.IntegerField()
    # Цена автоматически определяется на основе истории цен на дату поставки
    price = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "purchase"
        ordering = ["-purchase_date", "id"]
        # Бизнес-правила:
        # 1) Количество строго больше нуля
        # 2) Цена строго больше нуля
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="ck_purchase_quantity_gt_0",
            ),
            models.CheckConstraint(
                condition=Q(price__gt=0),
                name="ck_purchase_price_gt_0",
            ),
        ]

    def __str__(self) -> str:
        return f"Purchase #{self.id}: {self.supplier_part} on {self.purchase_date} (qty: {self.quantity}, price: {self.price})"
