from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from suppliers.models import Part, PriceHistory, Purchase, Supplier, SupplierPart


class PermissionTestMixin:
    @staticmethod
    def create_user(username: str, password: str, group_name: str) -> User:
        user = User.objects.create_user(username=username, password=password)
        user.groups.add(Group.objects.get(name=group_name))
        user.refresh_from_db()
        return user


class RoleBootstrapTests(TestCase):
    def test_expected_groups_are_created_with_permissions(self):
        self.assertTrue(Group.objects.filter(name="Администратор").exists())
        self.assertTrue(Group.objects.filter(name="Менеджер по закупкам").exists())
        self.assertTrue(Group.objects.filter(name="Пользователь просмотра").exists())

        admin_group = Group.objects.get(name="Администратор")
        manager_group = Group.objects.get(name="Менеджер по закупкам")
        viewer_group = Group.objects.get(name="Пользователь просмотра")

        self.assertTrue(admin_group.permissions.filter(codename="delete_supplier").exists())
        self.assertTrue(admin_group.permissions.filter(codename="view_user").exists())
        self.assertTrue(manager_group.permissions.filter(codename="add_purchase").exists())
        self.assertFalse(manager_group.permissions.filter(codename="delete_supplier").exists())
        self.assertTrue(viewer_group.permissions.filter(codename="view_pricehistory").exists())
        self.assertFalse(viewer_group.permissions.filter(codename="change_part").exists())

    def test_admin_group_members_become_staff(self):
        user = User.objects.create_user(username="admin-role", password="pass123")

        user.groups.add(Group.objects.get(name="Администратор"))
        user.refresh_from_db()

        self.assertTrue(user.is_staff)


class HtmlPermissionTests(PermissionTestMixin, TestCase):
    def setUp(self):
        self.supplier = Supplier.objects.create(
            name="Supplier One",
            address="Address",
            phone="+12345",
        )

    def test_anonymous_user_is_redirected_to_login_for_supplier_page(self):
        response = self.client.get(reverse("suppliers"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.headers["Location"])

    def test_viewer_can_open_supplier_list_but_not_create_page(self):
        viewer = self.create_user("viewer", "pass123", "Пользователь просмотра")
        self.client.force_login(viewer)

        list_response = self.client.get(reverse("suppliers"))
        create_response = self.client.get(reverse("supplier_create"))

        self.assertEqual(list_response.status_code, 200)
        self.assertNotContains(list_response, "Добавить поставщика")
        self.assertEqual(create_response.status_code, 403)

    def test_manager_can_open_supplier_create_page(self):
        manager = self.create_user("manager", "pass123", "Менеджер по закупкам")
        self.client.force_login(manager)

        response = self.client.get(reverse("supplier_create"))

        self.assertEqual(response.status_code, 200)

    def test_admin_group_user_can_open_admin_index(self):
        admin_user = self.create_user("role-admin", "pass123", "Администратор")
        self.client.force_login(admin_user)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)


class ApiPermissionTests(PermissionTestMixin, TestCase):
    def setUp(self):
        supplier = Supplier.objects.create(
            name="API Supplier",
            address="Address",
            phone="+12345",
        )
        part = Part.objects.create(
            article="ART-1",
            name="Part One",
            note="",
        )
        self.supplier_part = SupplierPart.objects.create(supplier=supplier, part=part)
        PriceHistory.objects.create(
            supplier_part=self.supplier_part,
            date_start="2026-01-01",
            price="10.00",
        )
        self.purchase = Purchase.objects.create(
            supplier_part=self.supplier_part,
            purchase_date="2026-01-10",
            quantity=2,
            price="10.00",
        )

    def test_anonymous_api_request_gets_unauthorized_json(self):
        response = self.client.get("/api/suppliers/")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"error": "Authentication required."})

    def test_viewer_can_read_but_cannot_create_supplier_via_api(self):
        viewer = self.create_user("viewer-api", "pass123", "Пользователь просмотра")
        self.client.force_login(viewer)

        get_response = self.client.get("/api/suppliers/")
        post_response = self.client.post(
            "/api/suppliers/",
            {"name": "New Supplier", "address": "Addr", "phone": "+54321"},
            content_type="application/json",
        )

        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(post_response.status_code, 403)
        self.assertEqual(post_response.json(), {"error": "Permission denied."})

    def test_manager_can_create_but_cannot_delete_supplier_via_api(self):
        manager = self.create_user("manager-api", "pass123", "Менеджер по закупкам")
        self.client.force_login(manager)

        create_response = self.client.post(
            "/api/suppliers/",
            {"name": "Created Supplier", "address": "Addr", "phone": "+54321"},
            content_type="application/json",
        )
        delete_response = self.client.delete(f"/api/suppliers/{self.supplier_part.supplier_id}/")

        self.assertEqual(create_response.status_code, 201)
        self.assertEqual(delete_response.status_code, 403)

