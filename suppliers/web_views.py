import json

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render

from suppliers.models import Part, PriceHistory, Purchase, Supplier, SupplierPart
from suppliers.permissions import web_permission_required
from suppliers.views import (
    _check_article_uniqueness,
    _check_name_uniqueness,
    _get_actual_price_for_date,
    _price_pair_date_exists,
    _supplier_part_pair_exists,
    _validate_part_payload,
    _validate_price_payload,
    _validate_purchase_payload,
    _validate_supplier_part_payload,
    _validate_supplier_payload,
)


def _extract_error_message(error_response):
    """
    Извлекает читаемое сообщение об ошибке из JsonResponse.
    Парсит JSON и возвращает текст ошибки без Unicode-экранирования.
    """
    try:
        if hasattr(error_response, 'content'):
            content = error_response.content.decode('utf-8')
            error_data = json.loads(content)
            if isinstance(error_data, dict) and 'error' in error_data:
                return error_data['error']
            return content
        return str(error_response)
    except (json.JSONDecodeError, AttributeError, UnicodeDecodeError):
        return str(error_response)


@login_required
def home_view(request):
    """Главная страница."""
    return render(request, 'home.html')


def login_view(request):
    """Страница входа в систему."""
    if request.user.is_authenticated:
        return redirect('home')
    
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        
        if not username or not password:
            messages.error(request, 'Введите имя пользователя и пароль.')
            return render(request, 'login.html')
        
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            messages.success(request, f'Добро пожаловать, {user.username}!')
            
            # Редирект на страницу, с которой пришли, или на главную
            next_url = request.GET.get('next', 'home')
            return redirect(next_url)
        else:
            messages.error(request, 'Неверное имя пользователя или пароль.')
            return render(request, 'login.html', {'username': username})
    
    return render(request, 'login.html')


def logout_view(request):
    """Выход из системы."""
    logout(request)
    messages.success(request, 'Вы успешно вышли из системы.')
    return redirect('login')


# ============================================================================
# ПОСТАВЩИКИ (Supplier)
# ============================================================================

@web_permission_required("suppliers.view_supplier")
def suppliers_view(request):
    """Список поставщиков из БД с поиском и пагинацией."""
    search_query = request.GET.get('search', '').strip()
    page_number = request.GET.get('page', 1)
    
    suppliers = Supplier.objects.all()
    if search_query:
        suppliers = suppliers.filter(name__icontains=search_query)
    
    # Пагинация: 20 записей на страницу
    paginator = Paginator(suppliers, 20)
    try:
        suppliers_page = paginator.page(page_number)
    except PageNotAnInteger:
        suppliers_page = paginator.page(1)
    except EmptyPage:
        suppliers_page = paginator.page(paginator.num_pages)
    
    return render(request, 'suppliers.html', {
        'suppliers': suppliers_page,
        'search_query': search_query
    })


@web_permission_required("suppliers.add_supplier")
def supplier_create_view(request):
    """Создание нового поставщика."""
    if request.method == 'POST':
        # Собираем данные из POST
        payload = {
            'name': request.POST.get('name', '').strip(),
            'address': request.POST.get('address', '').strip(),
            'phone': request.POST.get('phone', '').strip(),
        }
        
        # Используем существующую валидацию из API
        cleaned_payload, error = _validate_supplier_payload(payload, partial=False)
        if error:
            error_message = _extract_error_message(error)
            messages.error(request, f'Ошибка валидации: {error_message}')
            return render(request, 'supplier_form.html', {'form_data': payload})
        
        # Проверяем уникальность имени
        duplicate_error = _check_name_uniqueness(cleaned_payload['name'])
        if duplicate_error:
            messages.error(request, f'Поставщик с именем "{cleaned_payload["name"]}" уже существует.')
            return render(request, 'supplier_form.html', {'form_data': payload})
        
        # Создаем поставщика
        supplier = Supplier(
            name=cleaned_payload['name'],
            address=cleaned_payload['address'],
            phone=cleaned_payload['phone'],
        )
        
        try:
            supplier.full_clean()
            supplier.save()
            messages.success(request, f'Поставщик "{supplier.name}" успешно создан.')
            return redirect('suppliers')
        except ValidationError as e:
            messages.error(request, f'Ошибка валидации: {e}')
            return render(request, 'supplier_form.html', {'form_data': payload})
        except IntegrityError as e:
            messages.error(request, f'Ошибка базы данных: {e}')
            return render(request, 'supplier_form.html', {'form_data': payload})
    
    return render(request, 'supplier_form.html')


@web_permission_required("suppliers.change_supplier")
def supplier_edit_view(request, supplier_id):
    """Редактирование поставщика."""
    supplier = get_object_or_404(Supplier, id=supplier_id)
    
    if request.method == 'POST':
        payload = {
            'name': request.POST.get('name', '').strip(),
            'address': request.POST.get('address', '').strip(),
            'phone': request.POST.get('phone', '').strip(),
        }
        
        cleaned_payload, error = _validate_supplier_payload(payload, partial=False)
        if error:
            error_message = _extract_error_message(error)
            messages.error(request, f'Ошибка валидации: {error_message}')
            return render(request, 'supplier_form.html', {'form_data': payload, 'supplier': supplier})
        
        # Проверяем уникальность имени (исключая текущего поставщика)
        if cleaned_payload['name'] != supplier.name:
            duplicate_error = _check_name_uniqueness(cleaned_payload['name'], exclude_supplier_id=supplier.id)
            if duplicate_error:
                messages.error(request, f'Поставщик с именем "{cleaned_payload["name"]}" уже существует.')
                return render(request, 'supplier_form.html', {'form_data': payload, 'supplier': supplier})
        
        # Обновляем поставщика
        supplier.name = cleaned_payload['name']
        supplier.address = cleaned_payload['address']
        supplier.phone = cleaned_payload['phone']
        
        try:
            supplier.full_clean()
            supplier.save()
            messages.success(request, f'Поставщик "{supplier.name}" успешно обновлен.')
            return redirect('suppliers')
        except ValidationError as e:
            messages.error(request, f'Ошибка валидации: {e}')
            return render(request, 'supplier_form.html', {'form_data': payload, 'supplier': supplier})
        except IntegrityError as e:
            messages.error(request, f'Ошибка базы данных: {e}')
            return render(request, 'supplier_form.html', {'form_data': payload, 'supplier': supplier})
    
    return render(request, 'supplier_form.html', {'supplier': supplier})


@web_permission_required("suppliers.delete_supplier")
def supplier_delete_view(request, supplier_id):
    """Удаление поставщика."""
    supplier = get_object_or_404(Supplier, id=supplier_id)
    
    if request.method == 'POST':
        supplier_name = supplier.name
        try:
            supplier.delete()
            messages.success(request, f'Поставщик "{supplier_name}" успешно удален.')
        except Exception as e:
            messages.error(request, f'Ошибка при удалении: {e}')
        return redirect('suppliers')
    
    return render(request, 'supplier_confirm_delete.html', {'supplier': supplier})


# ============================================================================
# ДЕТАЛИ (Part)
# ============================================================================

@web_permission_required("suppliers.view_part")
def parts_view(request):
    """Список деталей из БД с поиском и пагинацией."""
    search_query = request.GET.get('search', '').strip()
    page_number = request.GET.get('page', 1)
    
    parts = Part.objects.all()
    if search_query:
        # Поиск по артикулу или названию
        from django.db.models import Q
        parts = parts.filter(Q(article__icontains=search_query) | Q(name__icontains=search_query))
    
    # Пагинация: 20 записей на страницу
    paginator = Paginator(parts, 20)
    try:
        parts_page = paginator.page(page_number)
    except PageNotAnInteger:
        parts_page = paginator.page(1)
    except EmptyPage:
        parts_page = paginator.page(paginator.num_pages)
    
    return render(request, 'parts.html', {
        'parts': parts_page,
        'search_query': search_query
    })


@web_permission_required("suppliers.add_part")
def part_create_view(request):
    """Создание новой детали."""
    if request.method == 'POST':
        payload = {
            'article': request.POST.get('article', '').strip(),
            'name': request.POST.get('name', '').strip(),
            'note': request.POST.get('note', '').strip(),
        }
        
        cleaned_payload, error = _validate_part_payload(payload, partial=False)
        if error:
            error_message = _extract_error_message(error)
            messages.error(request, f'Ошибка валидации: {error_message}')
            return render(request, 'part_form.html', {'form_data': payload})
        
        # Проверяем уникальность артикула
        duplicate_error = _check_article_uniqueness(cleaned_payload['article'])
        if duplicate_error:
            messages.error(request, f'Деталь с артикулом "{cleaned_payload["article"]}" уже существует.')
            return render(request, 'part_form.html', {'form_data': payload})
        
        part = Part(
            article=cleaned_payload['article'],
            name=cleaned_payload['name'],
            note=cleaned_payload.get('note', ''),
        )
        
        try:
            part.full_clean()
            part.save()
            messages.success(request, f'Деталь "{part.article}" успешно создана.')
            return redirect('parts')
        except ValidationError as e:
            messages.error(request, f'Ошибка валидации: {e}')
            return render(request, 'part_form.html', {'form_data': payload})
        except IntegrityError as e:
            messages.error(request, f'Ошибка базы данных: {e}')
            return render(request, 'part_form.html', {'form_data': payload})
    
    return render(request, 'part_form.html')


@web_permission_required("suppliers.change_part")
def part_edit_view(request, part_id):
    """Редактирование детали."""
    part = get_object_or_404(Part, id=part_id)
    
    if request.method == 'POST':
        payload = {
            'article': request.POST.get('article', '').strip(),
            'name': request.POST.get('name', '').strip(),
            'note': request.POST.get('note', '').strip(),
        }
        
        cleaned_payload, error = _validate_part_payload(payload, partial=False)
        if error:
            error_message = _extract_error_message(error)
            messages.error(request, f'Ошибка валидации: {error_message}')
            return render(request, 'part_form.html', {'form_data': payload, 'part': part})
        
        # Проверяем уникальность артикула (исключая текущую деталь)
        if cleaned_payload['article'] != part.article:
            duplicate_error = _check_article_uniqueness(cleaned_payload['article'], exclude_part_id=part.id)
            if duplicate_error:
                messages.error(request, f'Деталь с артикулом "{cleaned_payload["article"]}" уже существует.')
                return render(request, 'part_form.html', {'form_data': payload, 'part': part})
        
        part.article = cleaned_payload['article']
        part.name = cleaned_payload['name']
        part.note = cleaned_payload.get('note', '')
        
        try:
            part.full_clean()
            part.save()
            messages.success(request, f'Деталь "{part.article}" успешно обновлена.')
            return redirect('parts')
        except ValidationError as e:
            messages.error(request, f'Ошибка валидации: {e}')
            return render(request, 'part_form.html', {'form_data': payload, 'part': part})
        except IntegrityError as e:
            messages.error(request, f'Ошибка базы данных: {e}')
            return render(request, 'part_form.html', {'form_data': payload, 'part': part})
    
    return render(request, 'part_form.html', {'part': part})


@web_permission_required("suppliers.delete_part")
def part_delete_view(request, part_id):
    """Удаление детали."""
    part = get_object_or_404(Part, id=part_id)
    
    if request.method == 'POST':
        part_article = part.article
        try:
            part.delete()
            messages.success(request, f'Деталь "{part_article}" успешно удалена.')
        except Exception as e:
            messages.error(request, f'Ошибка при удалении: {e}')
        return redirect('parts')
    
    return render(request, 'part_confirm_delete.html', {'part': part})


# ============================================================================
# СВЯЗИ ПОСТАВЩИК-ДЕТАЛЬ (SupplierPart)
# ============================================================================

@web_permission_required("suppliers.view_supplierpart")
def supplier_parts_view(request):
    """Список связей поставщик-деталь из БД с пагинацией."""
    page_number = request.GET.get('page', 1)
    
    supplier_parts = SupplierPart.objects.select_related('supplier', 'part').all()
    
    # Пагинация: 20 записей на страницу
    paginator = Paginator(supplier_parts, 20)
    try:
        supplier_parts_page = paginator.page(page_number)
    except PageNotAnInteger:
        supplier_parts_page = paginator.page(1)
    except EmptyPage:
        supplier_parts_page = paginator.page(paginator.num_pages)
    
    return render(request, 'supplier_parts.html', {'supplier_parts': supplier_parts_page})


@web_permission_required("suppliers.add_supplierpart")
def supplier_part_create_view(request):
    """Создание новой связи поставщик-деталь."""
    suppliers = Supplier.objects.all()
    parts = Part.objects.all()
    
    if request.method == 'POST':
        supplier_id = request.POST.get('supplier_id', '').strip()
        part_id = request.POST.get('part_id', '').strip()
        
        payload = {
            'supplier_id': int(supplier_id) if supplier_id.isdigit() else None,
            'part_id': int(part_id) if part_id.isdigit() else None,
        }
        
        cleaned_payload, error = _validate_supplier_part_payload(payload)
        if error:
            error_message = _extract_error_message(error)
            messages.error(request, f'Ошибка валидации: {error_message}')
            return render(request, 'supplier_part_form.html', {
                'suppliers': suppliers,
                'parts': parts,
                'form_data': payload
            })
        
        # Проверяем существование поставщика и детали
        supplier = Supplier.objects.filter(id=cleaned_payload['supplier_id']).first()
        part = Part.objects.filter(id=cleaned_payload['part_id']).first()
        
        if not supplier:
            messages.error(request, f'Поставщик с id={cleaned_payload["supplier_id"]} не найден.')
            return render(request, 'supplier_part_form.html', {
                'suppliers': suppliers,
                'parts': parts,
                'form_data': payload
            })
        
        if not part:
            messages.error(request, f'Деталь с id={cleaned_payload["part_id"]} не найдена.')
            return render(request, 'supplier_part_form.html', {
                'suppliers': suppliers,
                'parts': parts,
                'form_data': payload
            })
        
        # Проверяем дубликат пары
        if _supplier_part_pair_exists(supplier.id, part.id):
            messages.error(request, f'Связь между поставщиком "{supplier.name}" и деталью "{part.article}" уже существует.')
            return render(request, 'supplier_part_form.html', {
                'suppliers': suppliers,
                'parts': parts,
                'form_data': payload
            })
        
        supplier_part = SupplierPart(
            supplier_id=supplier.id,
            part_id=part.id,
        )
        
        try:
            supplier_part.full_clean()
            supplier_part.save()
            messages.success(request, f'Связь "{supplier.name} → {part.article}" успешно создана.')
            return redirect('supplier_parts')
        except ValidationError as e:
            messages.error(request, f'Ошибка валидации: {e}')
            return render(request, 'supplier_part_form.html', {
                'suppliers': suppliers,
                'parts': parts,
                'form_data': payload
            })
        except IntegrityError as e:
            messages.error(request, f'Ошибка базы данных: {e}')
            return render(request, 'supplier_part_form.html', {
                'suppliers': suppliers,
                'parts': parts,
                'form_data': payload
            })
    
    return render(request, 'supplier_part_form.html', {
        'suppliers': suppliers,
        'parts': parts
    })


@web_permission_required("suppliers.delete_supplierpart")
def supplier_part_delete_view(request, supplier_part_id):
    """Удаление связи поставщик-деталь."""
    supplier_part = get_object_or_404(SupplierPart.objects.select_related('supplier', 'part'), id=supplier_part_id)
    
    if request.method == 'POST':
        link_name = f"{supplier_part.supplier.name} → {supplier_part.part.article}"
        try:
            supplier_part.delete()
            messages.success(request, f'Связь "{link_name}" успешно удалена.')
        except Exception as e:
            messages.error(request, f'Ошибка при удалении: {e}')
        return redirect('supplier_parts')
    
    return render(request, 'supplier_part_confirm_delete.html', {'supplier_part': supplier_part})


# ============================================================================
# ИСТОРИЯ ЦЕН (PriceHistory)
# ============================================================================

@web_permission_required("suppliers.view_pricehistory")
def prices_view(request):
    """Список истории цен из БД с фильтрами и пагинацией."""
    filter_supplier_id = request.GET.get('supplier_id', '').strip()
    filter_part_id = request.GET.get('part_id', '').strip()
    page_number = request.GET.get('page', 1)
    
    prices = PriceHistory.objects.select_related(
        'supplier_part',
        'supplier_part__supplier',
        'supplier_part__part'
    ).all()
    
    # Применяем фильтры
    if filter_supplier_id:
        prices = prices.filter(supplier_part__supplier_id=filter_supplier_id)
    if filter_part_id:
        prices = prices.filter(supplier_part__part_id=filter_part_id)
    
    # Пагинация: 20 записей на страницу
    paginator = Paginator(prices, 20)
    try:
        prices_page = paginator.page(page_number)
    except PageNotAnInteger:
        prices_page = paginator.page(1)
    except EmptyPage:
        prices_page = paginator.page(paginator.num_pages)
    
    # Получаем списки для фильтров
    all_suppliers = Supplier.objects.all().order_by('name')
    all_parts = Part.objects.all().order_by('article')
    
    return render(request, 'prices.html', {
        'prices': prices_page,
        'all_suppliers': all_suppliers,
        'all_parts': all_parts,
        'filter_supplier_id': filter_supplier_id,
        'filter_part_id': filter_part_id,
    })


@web_permission_required("suppliers.add_pricehistory")
def price_create_view(request):
    """Создание новой записи цены."""
    supplier_parts = SupplierPart.objects.select_related('supplier', 'part').all()
    
    if request.method == 'POST':
        supplier_part_id = request.POST.get('supplier_part_id', '').strip()
        date_start = request.POST.get('date_start', '').strip()
        price = request.POST.get('price', '').strip()
        
        payload = {
            'supplier_part_id': int(supplier_part_id) if supplier_part_id.isdigit() else None,
            'date_start': date_start,
            'price': price,
        }
        
        cleaned_payload, error = _validate_price_payload(payload)
        if error:
            error_message = _extract_error_message(error)
            messages.error(request, f'Ошибка валидации: {error_message}')
            return render(request, 'price_form.html', {
                'supplier_parts': supplier_parts,
                'form_data': payload
            })
        
        # Проверяем существование связи
        supplier_part = SupplierPart.objects.filter(id=cleaned_payload['supplier_part_id']).first()
        if not supplier_part:
            messages.error(request, f'Связь поставщик-деталь с id={cleaned_payload["supplier_part_id"]} не найдена.')
            return render(request, 'price_form.html', {
                'supplier_parts': supplier_parts,
                'form_data': payload
            })
        
        # Проверяем дубликат даты
        if _price_pair_date_exists(supplier_part.id, cleaned_payload['date_start']):
            messages.error(request, f'Цена для этой связи на дату {cleaned_payload["date_start"]} уже существует.')
            return render(request, 'price_form.html', {
                'supplier_parts': supplier_parts,
                'form_data': payload
            })
        
        price_record = PriceHistory(
            supplier_part_id=supplier_part.id,
            date_start=cleaned_payload['date_start'],
            price=cleaned_payload['price'],
        )
        
        try:
            price_record.full_clean()
            price_record.save()
            messages.success(request, f'Цена успешно добавлена.')
            return redirect('prices')
        except ValidationError as e:
            messages.error(request, f'Ошибка валидации: {e}')
            return render(request, 'price_form.html', {
                'supplier_parts': supplier_parts,
                'form_data': payload
            })
        except IntegrityError as e:
            messages.error(request, f'Ошибка базы данных: {e}')
            return render(request, 'price_form.html', {
                'supplier_parts': supplier_parts,
                'form_data': payload
            })
    
    return render(request, 'price_form.html', {'supplier_parts': supplier_parts})


# ============================================================================
# ПОСТАВКИ (Purchase)
# ============================================================================

@web_permission_required("suppliers.view_purchase")
def purchases_view(request):
    """Список поставок из БД с фильтрами и пагинацией."""
    filter_supplier_id = request.GET.get('supplier_id', '').strip()
    filter_part_id = request.GET.get('part_id', '').strip()
    filter_date_from = request.GET.get('date_from', '').strip()
    filter_date_to = request.GET.get('date_to', '').strip()
    page_number = request.GET.get('page', 1)
    
    purchases = Purchase.objects.select_related(
        'supplier_part',
        'supplier_part__supplier',
        'supplier_part__part'
    ).all()
    
    # Применяем фильтры
    if filter_supplier_id:
        purchases = purchases.filter(supplier_part__supplier_id=filter_supplier_id)
    if filter_part_id:
        purchases = purchases.filter(supplier_part__part_id=filter_part_id)
    if filter_date_from:
        purchases = purchases.filter(purchase_date__gte=filter_date_from)
    if filter_date_to:
        purchases = purchases.filter(purchase_date__lte=filter_date_to)
    
    # Пагинация: 20 записей на страницу
    paginator = Paginator(purchases, 20)
    try:
        purchases_page = paginator.page(page_number)
    except PageNotAnInteger:
        purchases_page = paginator.page(1)
    except EmptyPage:
        purchases_page = paginator.page(paginator.num_pages)
    
    # Получаем списки для фильтров
    all_suppliers = Supplier.objects.all().order_by('name')
    all_parts = Part.objects.all().order_by('article')
    
    return render(request, 'purchases.html', {
        'purchases': purchases_page,
        'all_suppliers': all_suppliers,
        'all_parts': all_parts,
        'filter_supplier_id': filter_supplier_id,
        'filter_part_id': filter_part_id,
        'filter_date_from': filter_date_from,
        'filter_date_to': filter_date_to,
    })


@web_permission_required("suppliers.add_purchase")
def purchase_create_view(request):
    """Создание новой поставки."""
    supplier_parts = SupplierPart.objects.select_related('supplier', 'part').all()
    
    if request.method == 'POST':
        supplier_part_id = request.POST.get('supplier_part_id', '').strip()
        purchase_date = request.POST.get('purchase_date', '').strip()
        quantity = request.POST.get('quantity', '').strip()
        
        payload = {
            'supplier_part_id': int(supplier_part_id) if supplier_part_id.isdigit() else None,
            'purchase_date': purchase_date,
            'quantity': int(quantity) if quantity.isdigit() else None,
        }
        
        cleaned_payload, error = _validate_purchase_payload(payload)
        if error:
            error_message = _extract_error_message(error)
            messages.error(request, f'Ошибка валидации: {error_message}')
            return render(request, 'purchase_form.html', {
                'supplier_parts': supplier_parts,
                'form_data': payload
            })
        
        # Проверяем существование связи
        supplier_part = SupplierPart.objects.filter(id=cleaned_payload['supplier_part_id']).first()
        if not supplier_part:
            messages.error(request, f'Связь поставщик-деталь с id={cleaned_payload["supplier_part_id"]} не найдена.')
            return render(request, 'purchase_form.html', {
                'supplier_parts': supplier_parts,
                'form_data': payload
            })
        
        # Определяем актуальную цену на дату поставки
        actual_price, price_error = _get_actual_price_for_date(
            supplier_part.id,
            cleaned_payload['purchase_date']
        )
        if price_error:
            error_message = _extract_error_message(price_error)
            messages.error(request, f'Ошибка определения цены: {error_message}')
            return render(request, 'purchase_form.html', {
                'supplier_parts': supplier_parts,
                'form_data': payload
            })
        
        purchase = Purchase(
            supplier_part_id=supplier_part.id,
            purchase_date=cleaned_payload['purchase_date'],
            quantity=cleaned_payload['quantity'],
            price=actual_price,
        )
        
        try:
            purchase.full_clean()
            purchase.save()
            messages.success(request, f'Поставка успешно создана с ценой {actual_price}.')
            return redirect('purchases')
        except ValidationError as e:
            messages.error(request, f'Ошибка валидации: {e}')
            return render(request, 'purchase_form.html', {
                'supplier_parts': supplier_parts,
                'form_data': payload
            })
        except IntegrityError as e:
            messages.error(request, f'Ошибка базы данных: {e}')
            return render(request, 'purchase_form.html', {
                'supplier_parts': supplier_parts,
                'form_data': payload
            })
    
    return render(request, 'purchase_form.html', {'supplier_parts': supplier_parts})
