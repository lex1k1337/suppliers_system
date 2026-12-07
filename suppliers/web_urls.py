from django.urls import path

from . import web_views


urlpatterns = [
    path('', web_views.home_view, name='home'),
    path('login/', web_views.login_view, name='login'),
    path('logout/', web_views.logout_view, name='logout'),

    path('suppliers/', web_views.suppliers_view, name='suppliers'),
    path('suppliers/create/', web_views.supplier_create_view, name='supplier_create'),
    path('suppliers/<int:supplier_id>/edit/', web_views.supplier_edit_view, name='supplier_edit'),
    path('suppliers/<int:supplier_id>/delete/', web_views.supplier_delete_view, name='supplier_delete'),

    path('parts/', web_views.parts_view, name='parts'),
    path('parts/create/', web_views.part_create_view, name='part_create'),
    path('parts/<int:part_id>/edit/', web_views.part_edit_view, name='part_edit'),
    path('parts/<int:part_id>/delete/', web_views.part_delete_view, name='part_delete'),

    path('supplier-parts/', web_views.supplier_parts_view, name='supplier_parts'),
    path('supplier-parts/create/', web_views.supplier_part_create_view, name='supplier_part_create'),
    path(
        'supplier-parts/<int:supplier_part_id>/delete/',
        web_views.supplier_part_delete_view,
        name='supplier_part_delete',
    ),

    path('prices/', web_views.prices_view, name='prices'),
    path('prices/create/', web_views.price_create_view, name='price_create'),

    path('purchases/', web_views.purchases_view, name='purchases'),
    path('purchases/create/', web_views.purchase_create_view, name='purchase_create'),
]
