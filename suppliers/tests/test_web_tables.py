from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from suppliers.models import Part, PriceHistory, Purchase, Supplier, SupplierPart


class TableLayoutTests(TestCase):
    def setUp(self):
        viewer_group = Group.objects.get(name="Пользователь просмотра")
        self.user = User.objects.create_user(username="viewer", password="pass123")
        self.user.groups.add(viewer_group)

        supplier = Supplier.objects.create(
            name="ООО Тест",
            address="Екатеринбург",
            phone="+73431234567",
        )
        part = Part.objects.create(
            article="ART-001",
            name="Тестовая деталь",
            note="Примечание",
        )
        supplier_part = SupplierPart.objects.create(supplier=supplier, part=part)
        PriceHistory.objects.create(
            supplier_part=supplier_part,
            date_start="2026-01-01",
            price="100.00",
        )
        Purchase.objects.create(
            supplier_part=supplier_part,
            purchase_date="2026-01-10",
            quantity=5,
            price="100.00",
        )

    def test_main_tables_do_not_render_id_column(self):
        self.client.force_login(self.user)

        for route_name in ("suppliers", "parts", "supplier_parts", "prices", "purchases"):
            with self.subTest(route_name=route_name):
                response = self.client.get(reverse(route_name))

                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "<th>ID</th>", html=False)
