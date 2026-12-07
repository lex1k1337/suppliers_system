from django.test import SimpleTestCase
from django.urls import resolve, reverse


class WebUrlConfigurationTests(SimpleTestCase):
    def test_web_routes_are_served_by_suppliers_web_views(self):
        expected_views = {
            "home": "home_view",
            "login": "login_view",
            "logout": "logout_view",
            "suppliers": "suppliers_view",
            "supplier_create": "supplier_create_view",
            "supplier_edit": "supplier_edit_view",
            "supplier_delete": "supplier_delete_view",
            "parts": "parts_view",
            "part_create": "part_create_view",
            "part_edit": "part_edit_view",
            "part_delete": "part_delete_view",
            "supplier_parts": "supplier_parts_view",
            "supplier_part_create": "supplier_part_create_view",
            "supplier_part_delete": "supplier_part_delete_view",
            "prices": "prices_view",
            "price_create": "price_create_view",
            "purchases": "purchases_view",
            "purchase_create": "purchase_create_view",
        }
        kwargs_by_name = {
            "supplier_edit": {"supplier_id": 1},
            "supplier_delete": {"supplier_id": 1},
            "part_edit": {"part_id": 1},
            "part_delete": {"part_id": 1},
            "supplier_part_delete": {"supplier_part_id": 1},
        }

        for route_name, view_name in expected_views.items():
            with self.subTest(route_name=route_name):
                match = resolve(reverse(route_name, kwargs=kwargs_by_name.get(route_name)))

                self.assertEqual(match.func.__module__, "suppliers.web_views")
                self.assertEqual(match.func.__name__, view_name)

    def test_project_urlconf_does_not_own_web_view_functions(self):
        import config.urls

        self.assertFalse(hasattr(config.urls, "home_view"))
        self.assertFalse(hasattr(config.urls, "suppliers_view"))
