from django.contrib.auth.models import Group, User
from django.test import TestCase

from suppliers.models import Part, PriceHistory, Purchase, Supplier, SupplierPart


class PurchaseApiTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="manager", password="pass123")
        self.manager.groups.add(Group.objects.get(name="Менеджер по закупкам"))
        supplier = Supplier.objects.create(
            name="Test Supplier",
            address="Test Address",
            phone="+12345",
        )
        part = Part.objects.create(
            article="TEST-001",
            name="Test Part",
            note="",
        )
        self.supplier_part = SupplierPart.objects.create(
            supplier=supplier,
            part=part,
        )
        PriceHistory.objects.create(
            supplier_part=self.supplier_part,
            date_start="2026-01-01",
            price="10.00",
        )
        PriceHistory.objects.create(
            supplier_part=self.supplier_part,
            date_start="2026-04-01",
            price="15.50",
        )

    def test_purchase_creation_uses_actual_price_for_purchase_date(self):
        self.client.force_login(self.manager)

        response = self.client.post(
            "/api/purchases/",
            {
                "supplier_part_id": self.supplier_part.id,
                "purchase_date": "2026-04-15",
                "quantity": 3,
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["price"], "15.50")

        purchase = Purchase.objects.get()
        self.assertEqual(purchase.price, PriceHistory.objects.get(price="15.50").price)
        self.assertEqual(purchase.quantity, 3)

    def test_purchase_creation_requires_authentication(self):
        response = self.client.post(
            "/api/purchases/",
            {
                "supplier_part_id": self.supplier_part.id,
                "purchase_date": "2026-04-15",
                "quantity": 3,
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"error": "Authentication required."})
