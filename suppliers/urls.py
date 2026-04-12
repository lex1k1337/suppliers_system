"""
Маршруты API приложения suppliers.

Группы endpoint-ов:
- suppliers/*
- parts/*
- supplier-parts/*
- prices/*
- purchases/*
"""

from django.urls import path

from . import views


urlpatterns = [
    # --- Supplier ---
    path("suppliers/", views.suppliers_collection_view, name="supplier_collection"),
    path("suppliers/search/", views.supplier_search_view, name="supplier_search"),
    path("suppliers/<int:supplier_id>/", views.supplier_detail_view, name="supplier_detail"),

    # --- Part ---
    path("parts/", views.parts_collection_view, name="part_collection"),
    path("parts/search/", views.part_search_view, name="part_search"),
    path("parts/<int:part_id>/", views.part_detail_view, name="part_detail"),

    # --- SupplierPart ---
    path("supplier-parts/", views.supplier_parts_collection_view, name="supplier_part_collection"),
    path("supplier-parts/exists/", views.supplier_part_exists_view, name="supplier_part_exists"),
    path("supplier-parts/<int:supplier_part_id>/", views.supplier_part_detail_view, name="supplier_part_detail"),

    # --- PriceHistory ---
    path("prices/", views.prices_collection_view, name="price_collection"),
    path("prices/supplier-part/<int:supplier_part_id>/", views.prices_by_supplier_part_view, name="prices_by_supplier_part"),
    path("prices/unique-date/", views.price_unique_date_view, name="price_unique_date"),

    # --- Purchase ---
    path("purchases/", views.purchases_collection_view, name="purchase_collection"),
    path("purchases/<int:purchase_id>/", views.purchase_detail_view, name="purchase_detail"),
    path("purchases/supplier-part/<int:supplier_part_id>/", views.purchases_by_supplier_part_view, name="purchases_by_supplier_part"),
]
