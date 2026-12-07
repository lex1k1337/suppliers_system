from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse


class UserAdminTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            username="superadmin",
            email="admin@example.com",
            password="pass123",
        )
        self.manager_group = Group.objects.get(name="Менеджер по закупкам")
        self.target_user = User.objects.create_user(
            username="manager1",
            email="manager@example.com",
            password="pass123",
        )
        self.target_user.groups.add(self.manager_group)
        self.client.force_login(self.admin_user)

    def test_user_changelist_shows_role_groups(self):
        response = self.client.get(reverse("admin:auth_user_changelist"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Роли")
        self.assertContains(response, "Менеджер по закупкам")

    def test_user_change_form_contains_groups_section(self):
        response = self.client.get(reverse("admin:auth_user_change", args=[self.target_user.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Роли и доступ")
        self.assertContains(response, "groups")

    def test_admin_uses_histories_label_for_price_history_model(self):
        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Price histories")
        self.assertNotContains(response, "Price historys")
