from django.contrib import admin
from django.urls import include, path
from django.shortcuts import render


def home_view(request):
    return render(request, 'home.html')


def login_view(request):
    return render(request, 'login.html')


def suppliers_view(request):
    suppliers = [
        {'name': 'ООО Ромашка', 'address': 'Москва, ул. Ленина, 10', 'phone': '+7 900 111-22-33'},
        # {'name': 'ЗАО Вектор', 'address': 'Санкт-Петербург, Невский пр., 25', 'phone': '+7 900 222-33-44'},
        # {'name': 'ИП Смирнов', 'address': 'Казань, ул. Баумана, 7', 'phone': '+7 900 333-44-55'},
    ]
    return render(request, 'suppliers.html', {'suppliers': suppliers})


def supplier_create_view(request):
    return render(request, 'supplier_form.html')


def parts_view(request):
    parts = [
        {'article': 'A-100', 'name': 'Подшипник', 'note': 'Для редуктора'},
        # {'article': 'B-205', 'name': 'Втулка', 'note': 'Стальная'},
        # {'article': 'C-310', 'name': 'Шестерня', 'note': 'Повышенная износостойкость'},
    ]
    return render(request, 'parts.html', {'parts': parts})


def part_create_view(request):
    return render(request, 'part_form.html')


def supplier_parts_view(request):
    supplier_parts = [
        {'supplier': 'ООО Ромашка', 'part': 'Подшипник'},
        # {'supplier': 'ЗАО Вектор', 'part': 'Втулка'},
        # {'supplier': 'ИП Смирнов', 'part': 'Шестерня'},
    ]
    return render(request, 'supplier_parts.html', {'supplier_parts': supplier_parts})


def supplier_part_create_view(request):
    return render(request, 'supplier_part_form.html')


def prices_view(request):
    prices = [
        {'supplier': 'ООО Ромашка', 'part': 'Подшипник', 'start_date': '01-01-2026', 'value': 1200},
        # {'supplier': 'ООО Ромашка', 'part': 'Подшипник', 'start_date': '2025-05-01', 'value': 1350},
        # {'supplier': 'ЗАО Вектор', 'part': 'Втулка', 'start_date': '2025-02-15', 'value': 780},
        # {'supplier': 'ИП Смирнов', 'part': 'Шестерня', 'start_date': '2025-03-20', 'value': 2200},
    ]
    return render(request, 'prices.html', {'prices': prices})


def price_create_view(request):
    return render(request, 'price_form.html')


def purchases_view(request):
    purchases = [
        {'supplier': 'ООО Ромашка', 'part': 'Подшипник', 'purchase_date': '2025-05-12', 'quantity': 50, 'price': 1350},
        # {'supplier': 'ЗАО Вектор', 'part': 'Втулка', 'purchase_date': '2025-04-18', 'quantity': 120, 'price': 780},
        # {'supplier': 'ИП Смирнов', 'part': 'Шестерня', 'purchase_date': '2025-06-03', 'quantity': 30, 'price': 2200},
    ]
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
