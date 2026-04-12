from django.contrib import admin

from .models import Part, PriceHistory, Purchase, Supplier, SupplierPart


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
