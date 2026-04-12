from django.contrib import admin
from django.urls import include, path
from django.shortcuts import render

from suppliers.models import Part, PriceHistory, Purchase, Supplier, SupplierPart


def home_view(request):
    return render(request, 'home.html')


def login_view(request):
    return render(request, 'login.html')


def suppliers_view(request):
    """Список поставщиков из БД."""
    suppliers = Supplier.objects.all()
    return render(request, 'suppliers.html', {'suppliers': suppliers})


def supplier_create_view(request):
    return render(request, 'supplier_form.html')


def parts_view(request):
    """Список деталей из БД."""
    parts = Part.objects.all()
    return render(request, 'parts.html', {'parts': parts})


def part_create_view(request):
    return render(request, 'part_form.html')


def supplier_parts_view(request):
    """Список связей поставщик-деталь из БД."""
    supplier_parts = SupplierPart.objects.select_related('supplier', 'part').all()
    return render(request, 'supplier_parts.html', {'supplier_parts': supplier_parts})


def supplier_part_create_view(request):
    return render(request, 'supplier_part_form.html')


def prices_view(request):
    """Список истории цен из БД."""
    prices = PriceHistory.objects.select_related(
        'supplier_part',
        'supplier_part__supplier',
        'supplier_part__part'
    ).all()
    return render(request, 'prices.html', {'prices': prices})


def price_create_view(request):
    return render(request, 'price_form.html')


def purchases_view(request):
    """Список поставок из БД."""
    purchases = Purchase.objects.select_related(
        'supplier_part',
        'supplier_part__supplier',
        'supplier_part__part'
    ).all()
    return render(request, 'purchases.html', {'purchases': purchases})


def purchase_create_view(request):
    return render(request, 'purchase_form.html')


urlpatterns = [
    path('admin/', admin.site.urls),
    path("api/", include("suppliers.urls")),
    path('', home_view, name='home'),
    path('login/', login_view, name='login'),

    path('suppliers/', suppliers_view, name='suppliers'),
    path('suppliers/create/', supplier_create_view, name='supplier_create'),

    path('parts/', parts_view, name='parts'),
    path('parts/create/', part_create_view, name='part_create'),

    path('supplier-parts/', supplier_parts_view, name='supplier_parts'),
    path('supplier-parts/create/', supplier_part_create_view, name='supplier_part_create'),

    path('prices/', prices_view, name='prices'),
    path('prices/create/', price_create_view, name='price_create'),

    path('purchases/', purchases_view, name='purchases'),
    path('purchases/create/', purchase_create_view, name='purchase_create'),
]
