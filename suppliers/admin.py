from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from .models import Part, PriceHistory, Purchase, Supplier, SupplierPart


admin.site.unregister(User)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "roles_display", "is_staff")
    list_filter = ("is_staff", "is_superuser", "is_active", "groups")
    search_fields = ("username", "first_name", "last_name", "email")

    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Personal info", {"fields": ("first_name", "last_name", "email")}),
        (
            "Роли и доступ",
            {
                "fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions"),
                "description": "Назначайте роль через группы. Для этого проекта обычно достаточно одной группы на пользователя.",
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )

    @admin.display(description="Роли")
    def roles_display(self, obj):
        roles = list(obj.groups.values_list("name", flat=True))
        return ", ".join(roles) if roles else "-"


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "address", "phone")
    search_fields = ("name", "address", "phone")


@admin.register(Part)
class PartAdmin(admin.ModelAdmin):
    list_display = ("id", "article", "name")
    search_fields = ("article", "name")


@admin.register(SupplierPart)
class SupplierPartAdmin(admin.ModelAdmin):
    list_display = ("id", "supplier", "part")
    list_select_related = ("supplier", "part")


@admin.register(PriceHistory)
class PriceHistoryAdmin(admin.ModelAdmin):
    list_display = ("id", "supplier_part", "date_start", "price")
    list_select_related = ("supplier_part",)


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ("id", "supplier_part", "purchase_date", "quantity", "price")
    list_select_related = ("supplier_part", "supplier_part__supplier", "supplier_part__part")
    list_filter = ("purchase_date",)
    date_hierarchy = "purchase_date"
