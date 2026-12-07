"""
HTTP API для управления:
1) поставщиками (Supplier),
2) деталями (Part),
3) связями поставщик-деталь (SupplierPart),
4) историей цен (PriceHistory),
5) поставками (Purchase).

Стиль этого файла:
- все ответы в JSON;
- все ошибки тоже JSON с ключом "error";
- строгая валидация входных данных до записи в БД;
- дополнительные проверки уникальности и ссылочной целостности;
- защита от гонок через IntegrityError + ограничения БД.
"""

import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .models import Part, PriceHistory, Purchase, Supplier, SupplierPart
from .permissions import api_permission_required

# Разрешенные поля для Supplier API (чтобы не принимать "лишние" поля в body).
ALLOWED_FIELDS = {"name", "address", "phone"}
# Валидация телефона: допускаем +, цифры, скобки/пробелы/дефисы, длина 5-12.
PHONE_RE = re.compile(r"^\+?[0-9()\-\s]{5,12}$")
# Разрешенные поля для Part API.
PART_ALLOWED_FIELDS = {"article", "name", "note"}
# Артикул: буквы/цифры/._- (до 64 символов).
ARTICLE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]{0,63}$")
# Разрешенные поля для связи SupplierPart.
SUPPLIER_PART_ALLOWED_FIELDS = {"supplier_id", "part_id"}
# Разрешенные поля для создания записи цены.
PRICE_ALLOWED_FIELDS = {"supplier_part_id", "date_start", "price"}
# Разрешенные поля для создания поставки.
PURCHASE_ALLOWED_FIELDS = {"supplier_part_id", "purchase_date", "quantity"}


def _supplier_to_dict(supplier: Supplier) -> dict:
    """Сериализация Supplier в JSON-словарь."""
    return {
        "id": supplier.id,
        "name": supplier.name,
        "address": supplier.address,
        "phone": supplier.phone,
    }


def _part_to_dict(part: Part) -> dict:
    """Сериализация Part в JSON-словарь."""
    return {
        "id": part.id,
        "article": part.article,
        "name": part.name,
        "note": part.note,
    }


def _supplier_part_to_dict(supplier_part: SupplierPart) -> dict:
    """
    Сериализация связи SupplierPart.
    Добавляем не только id связей, но и читаемые поля поставщика/детали
    для удобства клиента.
    """
    return {
        "id": supplier_part.id,
        "supplier_id": supplier_part.supplier_id,
        "part_id": supplier_part.part_id,
        "supplier_name": supplier_part.supplier.name,
        "part_article": supplier_part.part.article,
        "part_name": supplier_part.part.name,
    }


def _price_to_dict(price_record: PriceHistory) -> dict:
    """
    Сериализация PriceHistory.
    price возвращаем строкой, чтобы избежать проблем точности float на клиенте.
    """
    return {
        "id": price_record.id,
        "supplier_part_id": price_record.supplier_part_id,
        "supplier_id": price_record.supplier_part.supplier_id,
        "part_id": price_record.supplier_part.part_id,
        "date_start": price_record.date_start.isoformat(),
        "price": str(price_record.price),
    }


def _purchase_to_dict(purchase: Purchase) -> dict:
    """
    Сериализация Purchase.
    Включаем информацию о поставщике и детали для удобства клиента.
    """
    return {
        "id": purchase.id,
        "supplier_part_id": purchase.supplier_part_id,
        "supplier_id": purchase.supplier_part.supplier_id,
        "supplier_name": purchase.supplier_part.supplier.name,
        "part_id": purchase.supplier_part.part_id,
        "part_article": purchase.supplier_part.part.article,
        "part_name": purchase.supplier_part.part.name,
        "purchase_date": purchase.purchase_date.isoformat(),
        "quantity": purchase.quantity,
        "price": str(purchase.price),
    }


def _error(message: str, status: int = 400) -> JsonResponse:
    """Единый формат ошибки API."""
    return JsonResponse({"error": message}, status=status)


def _validation_error_response(exc: ValidationError) -> JsonResponse:
    """Преобразуем Django ValidationError в JSON-ответ."""
    if hasattr(exc, "message_dict"):
        return JsonResponse({"error": exc.message_dict}, status=400)
    return _error(str(exc))


def _method_not_allowed(allowed_methods: list[str]) -> JsonResponse:
    """
    JSON-ответ для 405.
    Дополнительно выставляем заголовок Allow по HTTP-стандарту.
    """
    response = _error(
        f"Метод не разрешен. Разрешенные методы: {', '.join(allowed_methods)}",
        status=405,
    )
    response["Allow"] = ", ".join(allowed_methods)
    return response


def _integrity_error_response(exc: IntegrityError) -> JsonResponse:
    """
    Декодируем типичные DB-ошибки ограничений в человекочитаемые сообщения.
    Это особенно полезно при конкурентных запросах, когда приложение и БД
    одновременно защищают уникальность.
    """
    message = str(exc).lower()
    if (
        "supplier_name_key" in message
        or "uq_supplier_name_ci" in message
        or ("unique" in message and "name" in message)
    ):
        return _error("Поставщик с таким именем уже существует.")
    if (
        "part_article_key" in message
        or "uq_part_article_ci" in message
        or ("unique" in message and "article" in message)
    ):
        return _error("Деталь с таким артикулом уже существует.")
    if "uq_supplier_part_supplier_part" in message:
        return _error("Связь поставщик-деталь уже существует.")
    if "uq_price_history_supplier_part_date_start" in message:
        return _error("Цена для этой связи поставщик-деталь и даты уже существует.")
    if "ck_price_history_price_gt_0" in message:
        return _error("Цена должна быть больше 0.")
    if "ck_purchase_quantity_gt_0" in message:
        return _error("Количество должно быть больше 0.")
    if "ck_purchase_price_gt_0" in message:
        return _error("Цена поставки должна быть больше 0.")
    return _error("Нарушение ограничения базы данных.")


def _read_json_body(request: HttpRequest):
    """
    Безопасно читаем JSON body.
    Возвращаем:
    - dict: если JSON корректный объект,
    - None: если JSON битый или не объект.
    """
    if not request.body:
        return {}
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return None

    if not isinstance(payload, dict):
        return None
    return payload


def _normalize_text(value: str) -> str:
    """Единая нормализация строковых полей."""
    return value.strip()


def _validate_supplier_payload(payload: dict, partial: bool) -> tuple[dict | None, JsonResponse | None]:
    """
    Валидация входных данных Supplier.
    partial=False для POST/PUT (обязательные поля),
    partial=True для PATCH.
    """
    if payload is None:
        return None, _error("Неверный JSON. Ожидается JSON-объект.")

    unknown_fields = set(payload.keys()) - ALLOWED_FIELDS
    if unknown_fields:
        unknown = ", ".join(sorted(unknown_fields))
        return None, _error(f"Неизвестные поля: {unknown}")

    if not partial:
        missing = [field for field in ("name", "address", "phone") if field not in payload]
        if missing:
            return None, _error(f"Отсутствуют обязательные поля: {', '.join(missing)}")
    elif not payload:
        return None, _error("PATCH-запрос должен содержать хотя бы одно поле.")

    cleaned: dict = {}
    for field_name, max_len in (("name", 255), ("address", 255), ("phone", 12)):
        if field_name not in payload:
            continue

        raw_value = payload[field_name]
        if not isinstance(raw_value, str):
            field_names_ru = {"name": "Название", "address": "Адрес", "phone": "Телефон"}
            field_name_ru = field_names_ru.get(field_name, field_name)
            return None, _error(f"Поле '{field_name_ru}' должно быть строкой.")

        value = _normalize_text(raw_value)
        if not value:
            field_names_ru = {"name": "Название", "address": "Адрес", "phone": "Телефон"}
            field_name_ru = field_names_ru.get(field_name, field_name)
            return None, _error(f"Поле '{field_name_ru}' не может быть пустым.")
        if len(value) > max_len:
            if field_name == "phone":
                return None, _error(f"Телефон слишком длинный. Максимальная длина: {max_len} символов.")
            elif field_name == "name":
                return None, _error(f"Название слишком длинное. Максимальная длина: {max_len} символов.")
            elif field_name == "address":
                return None, _error(f"Адрес слишком длинный. Максимальная длина: {max_len} символов.")
            
        if field_name == "phone" and not PHONE_RE.fullmatch(value):
            return None, _error(
                "Неверный формат телефона. Разрешены только цифры, пробелы, +, -, скобки (от 5 до 12 символов)."
            )

        cleaned[field_name] = value

    if not partial and len(cleaned) != 3:
        return None, _error("Отсутствуют обязательные поля: name, address, phone")

    return cleaned, None


def _get_supplier_or_404(supplier_id: int) -> tuple[Supplier | None, JsonResponse | None]:
    """Ищем Supplier по id; при отсутствии возвращаем JSON 404."""
    supplier = Supplier.objects.filter(id=supplier_id).first()
    if supplier is None:
        return None, _error(f"Поставщик с id={supplier_id} не найден.", status=404)
    return supplier, None


def _get_part_or_404(part_id: int) -> tuple[Part | None, JsonResponse | None]:
    """Ищем Part по id; при отсутствии возвращаем JSON 404."""
    part = Part.objects.filter(id=part_id).first()
    if part is None:
        return None, _error(f"Деталь с id={part_id} не найдена.", status=404)
    return part, None


def _get_supplier_part_or_404(supplier_part_id: int) -> tuple[SupplierPart | None, JsonResponse | None]:
    """Ищем связь SupplierPart по id; при отсутствии возвращаем JSON 404."""
    supplier_part = (
        SupplierPart.objects.select_related("supplier", "part")
        .filter(id=supplier_part_id)
        .first()
    )
    if supplier_part is None:
        return None, _error(f"Связь поставщик-деталь с id={supplier_part_id} не найдена.", status=404)
    return supplier_part, None


def _get_price_or_404(price_id: int) -> tuple[PriceHistory | None, JsonResponse | None]:
    """Ищем запись цены по id; при отсутствии возвращаем JSON 404."""
    price_record = (
        PriceHistory.objects.select_related("supplier_part", "supplier_part__supplier", "supplier_part__part")
        .filter(id=price_id)
        .first()
    )
    if price_record is None:
        return None, _error(f"Запись истории цен с id={price_id} не найдена.", status=404)
    return price_record, None


def _get_purchase_or_404(purchase_id: int) -> tuple[Purchase | None, JsonResponse | None]:
    """Ищем запись поставки по id; при отсутствии возвращаем JSON 404."""
    purchase = (
        Purchase.objects.select_related("supplier_part", "supplier_part__supplier", "supplier_part__part")
        .filter(id=purchase_id)
        .first()
    )
    if purchase is None:
        return None, _error(f"Поставка с id={purchase_id} не найдена.", status=404)
    return purchase, None


def _check_name_uniqueness(name: str, exclude_supplier_id: int | None = None) -> JsonResponse | None:
    """
    Проверка уникальности имени поставщика (без учета регистра).
    exclude_supplier_id нужен при обновлении, чтобы не конфликтовать с самим собой.
    """
    queryset = Supplier.objects.filter(name__iexact=name)
    if exclude_supplier_id is not None:
        queryset = queryset.exclude(id=exclude_supplier_id)
    if queryset.exists():
        return _error(f"Поставщик с именем '{name}' уже существует.")
    return None


def _check_article_uniqueness(article: str, exclude_part_id: int | None = None) -> JsonResponse | None:
    """Проверка уникальности артикула детали (без учета регистра)."""
    queryset = Part.objects.filter(article__iexact=article)
    if exclude_part_id is not None:
        queryset = queryset.exclude(id=exclude_part_id)
    if queryset.exists():
        return _error(f"Деталь с артикулом '{article}' уже существует.")
    return None


def _parse_positive_int(value, field_name: str) -> tuple[int | None, JsonResponse | None]:
    """
    Разбор положительного int из JSON/query параметров.
    bool специально запрещаем, т.к. в Python bool наследуется от int.
    """
    if isinstance(value, bool):
        field_names_ru = {
            "supplier_id": "ID поставщика",
            "part_id": "ID детали",
            "supplier_part_id": "ID связи поставщик-деталь",
            "quantity": "Количество"
        }
        field_name_ru = field_names_ru.get(field_name, field_name)
        return None, _error(f"Поле '{field_name_ru}' должно быть целым числом.")
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and value.strip().isdigit():
        parsed = int(value.strip())
    else:
        field_names_ru = {
            "supplier_id": "ID поставщика",
            "part_id": "ID детали",
            "supplier_part_id": "ID связи поставщик-деталь",
            "quantity": "Количество"
        }
        field_name_ru = field_names_ru.get(field_name, field_name)
        return None, _error(f"Поле '{field_name_ru}' должно быть целым числом.")

    if parsed <= 0:
        field_names_ru = {
            "supplier_id": "ID поставщика",
            "part_id": "ID детали",
            "supplier_part_id": "ID связи поставщик-деталь",
            "quantity": "Количество"
        }
        field_name_ru = field_names_ru.get(field_name, field_name)
        return None, _error(f"Поле '{field_name_ru}' должно быть больше 0.")
    return parsed, None


def _validate_supplier_part_payload(payload: dict) -> tuple[dict | None, JsonResponse | None]:
    """Валидация тела запроса для создания связи SupplierPart."""
    if payload is None:
        return None, _error("Неверный JSON. Ожидается JSON-объект.")

    unknown_fields = set(payload.keys()) - SUPPLIER_PART_ALLOWED_FIELDS
    if unknown_fields:
        unknown = ", ".join(sorted(unknown_fields))
        return None, _error(f"Неизвестные поля: {unknown}")

    missing = [field for field in ("supplier_id", "part_id") if field not in payload]
    if missing:
        return None, _error(f"Отсутствуют обязательные поля: {', '.join(missing)}")

    supplier_id, supplier_error = _parse_positive_int(payload["supplier_id"], "supplier_id")
    if supplier_error:
        return None, supplier_error

    part_id, part_error = _parse_positive_int(payload["part_id"], "part_id")
    if part_error:
        return None, part_error

    return {"supplier_id": supplier_id, "part_id": part_id}, None


def _supplier_part_pair_exists(supplier_id: int, part_id: int, exclude_id: int | None = None) -> bool:
    """Проверка существования пары (supplier_id, part_id)."""
    queryset = SupplierPart.objects.filter(supplier_id=supplier_id, part_id=part_id)
    if exclude_id is not None:
        queryset = queryset.exclude(id=exclude_id)
    return queryset.exists()


def _parse_iso_date(value, field_name: str) -> tuple[date | None, JsonResponse | None]:
    """Проверка даты в формате YYYY-MM-DD с валидацией года."""
    if not isinstance(value, str):
        return None, _error(f"Поле '{field_name}' должно быть строкой в формате YYYY-MM-DD.")
    raw = value.strip()
    if not raw:
        return None, _error(f"Поле '{field_name}' не может быть пустым.")
    try:
        parsed = date.fromisoformat(raw)
    except ValueError:
        return None, _error(f"Поле '{field_name}' должно быть корректной датой в формате YYYY-MM-DD.")
    
    # Валидация года (от 1900 до 2100)
    if parsed.year < 1900 or parsed.year > 2100:
        return None, _error(f"Год в поле '{field_name}' должен быть в диапазоне от 1900 до 2100.")
    
    return parsed, None


def _parse_price(value) -> tuple[Decimal | None, JsonResponse | None]:
    """Проверка цены: число и строго > 0."""
    if isinstance(value, bool):
        return None, _error("Поле 'Цена' должно быть числом.")
    try:
        parsed = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError):
        return None, _error("Поле 'Цена' должно быть корректным числом.")
    if parsed <= 0:
        return None, _error("Поле 'Цена' должно быть больше 0.")
    return parsed, None


def _validate_price_payload(payload: dict) -> tuple[dict | None, JsonResponse | None]:
    """Валидация тела запроса для создания записи цены."""
    if payload is None:
        return None, _error("Неверный JSON. Ожидается JSON-объект.")

    unknown_fields = set(payload.keys()) - PRICE_ALLOWED_FIELDS
    if unknown_fields:
        unknown = ", ".join(sorted(unknown_fields))
        return None, _error(f"Неизвестные поля: {unknown}")

    missing = [field for field in ("supplier_part_id", "date_start", "price") if field not in payload]
    if missing:
        return None, _error(f"Отсутствуют обязательные поля: {', '.join(missing)}")

    supplier_part_id, supplier_part_id_error = _parse_positive_int(payload["supplier_part_id"], "supplier_part_id")
    if supplier_part_id_error:
        return None, supplier_part_id_error

    date_start, date_error = _parse_iso_date(payload["date_start"], "date_start")
    if date_error:
        return None, date_error

    price_value, price_error = _parse_price(payload["price"])
    if price_error:
        return None, price_error

    return {
        "supplier_part_id": supplier_part_id,
        "date_start": date_start,
        "price": price_value,
    }, None


def _price_pair_date_exists(supplier_part_id: int, date_start: date, exclude_id: int | None = None) -> bool:
    """Проверка уникальности даты внутри одной пары supplier_part."""
    queryset = PriceHistory.objects.filter(supplier_part_id=supplier_part_id, date_start=date_start)
    if exclude_id is not None:
        queryset = queryset.exclude(id=exclude_id)
    return queryset.exists()


def _validate_part_payload(
    payload: dict,
    partial: bool,
    require_note: bool = False,
) -> tuple[dict | None, JsonResponse | None]:
    """
    Валидация входных данных Part.
    require_note=True используется для PUT, когда note обязателен.
    """
    if payload is None:
        return None, _error("Неверный JSON. Ожидается JSON-объект.")

    unknown_fields = set(payload.keys()) - PART_ALLOWED_FIELDS
    if unknown_fields:
        unknown = ", ".join(sorted(unknown_fields))
        return None, _error(f"Неизвестные поля: {unknown}")

    if not partial:
        missing = [field for field in ("article", "name") if field not in payload]
        if missing:
            return None, _error(f"Отсутствуют обязательные поля: {', '.join(missing)}")
        if require_note and "note" not in payload:
            return None, _error("Отсутствуют обязательные поля: note")
    elif not payload:
        return None, _error("PATCH-запрос должен содержать хотя бы одно поле.")

    cleaned: dict = {}

    if "article" in payload:
        raw_article = payload["article"]
        if not isinstance(raw_article, str):
            return None, _error("Поле 'Артикул' должно быть строкой.")
        article = _normalize_text(raw_article)
        if not article:
            return None, _error("Поле 'Артикул' не может быть пустым.")
        if len(article) > 64:
            return None, _error("Поле 'Артикул' слишком длинное. Максимальная длина: 64.")
        if not ARTICLE_RE.fullmatch(article):
            return None, _error(
                "Поле 'Артикул' имеет неверный формат. Разрешены: буквы, цифры, точка, подчеркивание, дефис."
            )
        cleaned["article"] = article

    if "name" in payload:
        raw_name = payload["name"]
        if not isinstance(raw_name, str):
            return None, _error("Поле 'Название' должно быть строкой.")
        name = _normalize_text(raw_name)
        if not name:
            return None, _error("Поле 'Название' не может быть пустым.")
        if len(name) > 255:
            return None, _error("Поле 'Название' слишком длинное. Максимальная длина: 255.")
        cleaned["name"] = name

    if "note" in payload:
        raw_note = payload["note"]
        if not isinstance(raw_note, str):
            return None, _error("Поле 'Примечание' должно быть строкой.")
        note = raw_note.strip()
        # Примечание может быть пустым
        cleaned["note"] = note

    if not partial and ("article" not in cleaned or "name" not in cleaned):
        return None, _error("Отсутствуют обязательные поля: article, name")

    return cleaned, None


def _get_actual_price_for_date(supplier_part_id: int, target_date: date) -> tuple[Decimal | None, JsonResponse | None]:
    """
    Определяет актуальную цену для пары supplier_part на указанную дату.
    Возвращает последнюю цену, у которой date_start <= target_date.
    Если подходящая цена не найдена, возвращает ошибку.
    """
    price_record = (
        PriceHistory.objects.filter(
            supplier_part_id=supplier_part_id,
            date_start__lte=target_date,
        )
        .order_by("-date_start", "-id")
        .first()
    )
    
    if price_record is None:
        return None, _error(
            f"Цена не найдена для связи поставщик-деталь (id={supplier_part_id}) на дату {target_date.isoformat()} или ранее. "
            "Пожалуйста, добавьте запись истории цен перед созданием поставки."
        )
    
    return price_record.price, None


def _validate_purchase_payload(payload: dict) -> tuple[dict | None, JsonResponse | None]:
    """Валидация тела запроса для создания поставки."""
    if payload is None:
        return None, _error("Неверный JSON. Ожидается JSON-объект.")

    unknown_fields = set(payload.keys()) - PURCHASE_ALLOWED_FIELDS
    if unknown_fields:
        unknown = ", ".join(sorted(unknown_fields))
        return None, _error(f"Неизвестные поля: {unknown}")

    missing = [field for field in ("supplier_part_id", "purchase_date", "quantity") if field not in payload]
    if missing:
        return None, _error(f"Отсутствуют обязательные поля: {', '.join(missing)}")

    supplier_part_id, supplier_part_id_error = _parse_positive_int(payload["supplier_part_id"], "supplier_part_id")
    if supplier_part_id_error:
        return None, supplier_part_id_error

    purchase_date, date_error = _parse_iso_date(payload["purchase_date"], "purchase_date")
    if date_error:
        return None, date_error

    quantity, quantity_error = _parse_positive_int(payload["quantity"], "quantity")
    if quantity_error:
        return None, quantity_error

    return {
        "supplier_part_id": supplier_part_id,
        "purchase_date": purchase_date,
        "quantity": quantity,
    }, None


@csrf_exempt
@api_permission_required(GET="suppliers.view_supplier", POST="suppliers.add_supplier")
def suppliers_collection_view(request: HttpRequest):
    """
    Supplier collection endpoint:
    - POST: создание поставщика
    - GET: список поставщиков
    """
    if request.method == "POST":
        payload = _read_json_body(request)
        cleaned_payload, error = _validate_supplier_payload(payload, partial=False)
        if error:
            return error
        duplicate_error = _check_name_uniqueness(cleaned_payload["name"])
        if duplicate_error:
            return duplicate_error

        supplier = Supplier(
            name=cleaned_payload["name"],
            address=cleaned_payload["address"],
            phone=cleaned_payload["phone"],
        )
        try:
            supplier.full_clean()
        except ValidationError as exc:
            return _validation_error_response(exc)
        try:
            supplier.save()
        except IntegrityError as exc:
            return _integrity_error_response(exc)
        return JsonResponse(_supplier_to_dict(supplier), status=201)

    if request.method == "GET":
        suppliers = Supplier.objects.all()
        data = [_supplier_to_dict(supplier) for supplier in suppliers]
        return JsonResponse(data, safe=False)

    return _method_not_allowed(["GET", "POST"])


@csrf_exempt
@api_permission_required(
    GET="suppliers.view_supplier",
    PUT="suppliers.change_supplier",
    PATCH="suppliers.change_supplier",
    DELETE="suppliers.delete_supplier",
)
def supplier_detail_view(request: HttpRequest, supplier_id: int):
    """
    Supplier detail endpoint:
    - GET: получить поставщика по id
    - PUT/PATCH: обновить
    - DELETE: удалить
    """
    supplier, error = _get_supplier_or_404(supplier_id)
    if error:
        return error

    if request.method == "GET":
        return JsonResponse(_supplier_to_dict(supplier))

    if request.method in ("PUT", "PATCH"):
        payload = _read_json_body(request)
        cleaned_payload, validation_error = _validate_supplier_payload(
            payload,
            partial=(request.method == "PATCH"),
        )
        if validation_error:
            return validation_error
        if "name" in cleaned_payload:
            duplicate_error = _check_name_uniqueness(
                cleaned_payload["name"],
                exclude_supplier_id=supplier.id,
            )
            if duplicate_error:
                return duplicate_error

        for field, value in cleaned_payload.items():
            setattr(supplier, field, value)
        try:
            supplier.full_clean()
        except ValidationError as exc:
            return _validation_error_response(exc)
        try:
            supplier.save()
        except IntegrityError as exc:
            return _integrity_error_response(exc)
        return JsonResponse(_supplier_to_dict(supplier))

    if request.method == "DELETE":
        supplier.delete()
        return HttpResponse(status=204)

    return _method_not_allowed(["GET", "PUT", "PATCH", "DELETE"])


@api_permission_required(GET="suppliers.view_supplier")
def supplier_search_view(request: HttpRequest):
    """Поиск поставщиков по частичному совпадению имени."""
    if request.method != "GET":
        return _method_not_allowed(["GET"])

    query = request.GET.get("name", "")
    if not isinstance(query, str):
        return _error("Параметр запроса 'Название' должен быть строкой.")
    query = query.strip()
    if len(query) > 255:
        return _error("Параметр запроса 'Название' слишком длинный. Максимальная длина: 255.")

    suppliers = Supplier.objects.all()
    if query:
        suppliers = suppliers.filter(name__icontains=query)

    data = [_supplier_to_dict(supplier) for supplier in suppliers]
    return JsonResponse(data, safe=False)


@csrf_exempt
@api_permission_required(GET="suppliers.view_part", POST="suppliers.add_part")
def parts_collection_view(request: HttpRequest):
    """
    Part collection endpoint:
    - POST: создание детали
    - GET: список деталей
    """
    if request.method == "POST":
        payload = _read_json_body(request)
        cleaned_payload, error = _validate_part_payload(payload, partial=False)
        if error:
            return error

        duplicate_error = _check_article_uniqueness(cleaned_payload["article"])
        if duplicate_error:
            return duplicate_error

        part = Part(
            article=cleaned_payload["article"],
            name=cleaned_payload["name"],
            note=cleaned_payload.get("note", ""),
        )
        try:
            part.full_clean()
        except ValidationError as exc:
            return _validation_error_response(exc)
        try:
            part.save()
        except IntegrityError as exc:
            return _integrity_error_response(exc)
        return JsonResponse(_part_to_dict(part), status=201)

    if request.method == "GET":
        parts = Part.objects.all()
        data = [_part_to_dict(part) for part in parts]
        return JsonResponse(data, safe=False)

    return _method_not_allowed(["GET", "POST"])


@csrf_exempt
@api_permission_required(
    GET="suppliers.view_part",
    PUT="suppliers.change_part",
    PATCH="suppliers.change_part",
    DELETE="suppliers.delete_part",
)
def part_detail_view(request: HttpRequest, part_id: int):
    """
    Part detail endpoint:
    - GET: получить деталь по id
    - PUT/PATCH: обновить
    - DELETE: удалить
    """
    part, error = _get_part_or_404(part_id)
    if error:
        return error

    if request.method == "GET":
        return JsonResponse(_part_to_dict(part))

    if request.method in ("PUT", "PATCH"):
        payload = _read_json_body(request)
        cleaned_payload, validation_error = _validate_part_payload(
            payload,
            partial=(request.method == "PATCH"),
            require_note=(request.method == "PUT"),
        )
        if validation_error:
            return validation_error
        if "article" in cleaned_payload:
            duplicate_error = _check_article_uniqueness(
                cleaned_payload["article"],
                exclude_part_id=part.id,
            )
            if duplicate_error:
                return duplicate_error

        for field, value in cleaned_payload.items():
            setattr(part, field, value)
        try:
            part.full_clean()
        except ValidationError as exc:
            return _validation_error_response(exc)
        try:
            part.save()
        except IntegrityError as exc:
            return _integrity_error_response(exc)
        return JsonResponse(_part_to_dict(part))

    if request.method == "DELETE":
        part.delete()
        return HttpResponse(status=204)

    return _method_not_allowed(["GET", "PUT", "PATCH", "DELETE"])


@api_permission_required(GET="suppliers.view_part")
def part_search_view(request: HttpRequest):
    """Поиск деталей по артикулу и/или названию."""
    if request.method != "GET":
        return _method_not_allowed(["GET"])

    article_query = request.GET.get("article", "")
    name_query = request.GET.get("name", "")
    if not isinstance(article_query, str):
        return _error("Параметр запроса 'Артикул' должен быть строкой.")
    if not isinstance(name_query, str):
        return _error("Параметр запроса 'Название' должен быть строкой.")

    article_query = article_query.strip()
    name_query = name_query.strip()

    if article_query and len(article_query) > 64:
        return _error("Параметр запроса 'Артикул' слишком длинный. Максимальная длина: 64.")
    if name_query and len(name_query) > 255:
        return _error("Параметр запроса 'Название' слишком длинный. Максимальная длина: 255.")
    if article_query and not ARTICLE_RE.fullmatch(article_query):
        return _error(
            "Параметр запроса 'Артикул' имеет неверный формат. Разрешены: буквы, цифры, точка, подчеркивание, дефис."
        )

    parts = Part.objects.all()
    if article_query:
        parts = parts.filter(article__icontains=article_query)
    if name_query:
        parts = parts.filter(name__icontains=name_query)

    data = [_part_to_dict(part) for part in parts]
    return JsonResponse(data, safe=False)


@csrf_exempt
@api_permission_required(GET="suppliers.view_supplierpart", POST="suppliers.add_supplierpart")
def supplier_parts_collection_view(request: HttpRequest):
    """
    SupplierPart collection endpoint:
    - POST: создать связь поставщик-деталь
    - GET: список связей
    """
    if request.method == "POST":
        payload = _read_json_body(request)
        cleaned_payload, error = _validate_supplier_part_payload(payload)
        if error:
            return error

        supplier, supplier_error = _get_supplier_or_404(cleaned_payload["supplier_id"])
        if supplier_error:
            return supplier_error
        part, part_error = _get_part_or_404(cleaned_payload["part_id"])
        if part_error:
            return part_error

        if _supplier_part_pair_exists(supplier.id, part.id):
            return _error("Связь поставщик-деталь уже существует.")

        supplier_part = SupplierPart(
            supplier_id=supplier.id,
            part_id=part.id,
        )
        try:
            supplier_part.full_clean()
        except ValidationError as exc:
            return _validation_error_response(exc)
        try:
            supplier_part.save()
        except IntegrityError as exc:
            return _integrity_error_response(exc)

        supplier_part = SupplierPart.objects.select_related("supplier", "part").get(id=supplier_part.id)
        return JsonResponse(_supplier_part_to_dict(supplier_part), status=201)

    if request.method == "GET":
        supplier_parts = SupplierPart.objects.select_related("supplier", "part").all()
        data = [_supplier_part_to_dict(item) for item in supplier_parts]
        return JsonResponse(data, safe=False)

    return _method_not_allowed(["GET", "POST"])


@csrf_exempt
@api_permission_required(GET="suppliers.view_supplierpart", DELETE="suppliers.delete_supplierpart")
def supplier_part_detail_view(request: HttpRequest, supplier_part_id: int):
    """
    SupplierPart detail endpoint:
    - GET: получить связь по id
    - DELETE: удалить связь
    """
    supplier_part, error = _get_supplier_part_or_404(supplier_part_id)
    if error:
        return error

    if request.method == "GET":
        return JsonResponse(_supplier_part_to_dict(supplier_part))

    if request.method == "DELETE":
        supplier_part.delete()
        return HttpResponse(status=204)

    return _method_not_allowed(["GET", "DELETE"])


@api_permission_required(GET="suppliers.view_supplierpart")
def supplier_part_exists_view(request: HttpRequest):
    """Проверка существования пары supplier_id + part_id."""
    if request.method != "GET":
        return _method_not_allowed(["GET"])

    supplier_id_raw = request.GET.get("supplier_id")
    part_id_raw = request.GET.get("part_id")

    if supplier_id_raw is None or part_id_raw is None:
        return _error("Параметры запроса 'supplier_id' и 'part_id' обязательны.")

    supplier_id, supplier_id_error = _parse_positive_int(supplier_id_raw, "supplier_id")
    if supplier_id_error:
        return supplier_id_error
    part_id, part_id_error = _parse_positive_int(part_id_raw, "part_id")
    if part_id_error:
        return part_id_error

    exists = _supplier_part_pair_exists(supplier_id, part_id)
    return JsonResponse(
        {
            "supplier_id": supplier_id,
            "part_id": part_id,
            "exists": exists,
        }
    )


@csrf_exempt
@api_permission_required(GET="suppliers.view_pricehistory", POST="suppliers.add_pricehistory")
def prices_collection_view(request: HttpRequest):
    """
    PriceHistory collection endpoint:
    - POST: создать запись цены
    - GET: список цен с optional-фильтрами:
      supplier_part_id, supplier_id, part_id
    """
    if request.method == "POST":
        payload = _read_json_body(request)
        cleaned_payload, error = _validate_price_payload(payload)
        if error:
            return error

        supplier_part, supplier_part_error = _get_supplier_part_or_404(cleaned_payload["supplier_part_id"])
        if supplier_part_error:
            return supplier_part_error

        if _price_pair_date_exists(supplier_part.id, cleaned_payload["date_start"]):
            return _error("Цена для этой связи поставщик-деталь и даты уже существует.")

        price_record = PriceHistory(
            supplier_part_id=supplier_part.id,
            date_start=cleaned_payload["date_start"],
            price=cleaned_payload["price"],
        )
        try:
            price_record.full_clean()
        except ValidationError as exc:
            return _validation_error_response(exc)
        try:
            price_record.save()
        except IntegrityError as exc:
            return _integrity_error_response(exc)

        price_record = PriceHistory.objects.select_related(
            "supplier_part",
            "supplier_part__supplier",
            "supplier_part__part",
        ).get(id=price_record.id)
        return JsonResponse(_price_to_dict(price_record), status=201)

    if request.method == "GET":
        queryset = PriceHistory.objects.select_related(
            "supplier_part",
            "supplier_part__supplier",
            "supplier_part__part",
        ).all()

        supplier_part_id_raw = request.GET.get("supplier_part_id")
        supplier_id_raw = request.GET.get("supplier_id")
        part_id_raw = request.GET.get("part_id")

        if supplier_part_id_raw is not None:
            supplier_part_id, supplier_part_id_error = _parse_positive_int(supplier_part_id_raw, "supplier_part_id")
            if supplier_part_id_error:
                return supplier_part_id_error
            queryset = queryset.filter(supplier_part_id=supplier_part_id)

        if supplier_id_raw is not None:
            supplier_id, supplier_id_error = _parse_positive_int(supplier_id_raw, "supplier_id")
            if supplier_id_error:
                return supplier_id_error
            queryset = queryset.filter(supplier_part__supplier_id=supplier_id)

        if part_id_raw is not None:
            part_id, part_id_error = _parse_positive_int(part_id_raw, "part_id")
            if part_id_error:
                return part_id_error
            queryset = queryset.filter(supplier_part__part_id=part_id)

        data = [_price_to_dict(item) for item in queryset]
        return JsonResponse(data, safe=False)

    return _method_not_allowed(["GET", "POST"])


@api_permission_required(GET="suppliers.view_pricehistory")
def prices_by_supplier_part_view(request: HttpRequest, supplier_part_id: int):
    """Список цен для конкретной связи supplier_part."""
    if request.method != "GET":
        return _method_not_allowed(["GET"])

    supplier_part, error = _get_supplier_part_or_404(supplier_part_id)
    if error:
        return error

    prices = (
        PriceHistory.objects.select_related("supplier_part", "supplier_part__supplier", "supplier_part__part")
        .filter(supplier_part_id=supplier_part.id)
        .order_by("-date_start", "-id")
    )
    data = [_price_to_dict(item) for item in prices]
    return JsonResponse(data, safe=False)


@api_permission_required(GET="suppliers.view_pricehistory")
def price_unique_date_view(request: HttpRequest):
    """Проверка уникальности даты для пары supplier_part_id + date_start."""
    if request.method != "GET":
        return _method_not_allowed(["GET"])

    supplier_part_id_raw = request.GET.get("supplier_part_id")
    date_start_raw = request.GET.get("date_start")

    if supplier_part_id_raw is None or date_start_raw is None:
        return _error("Параметры запроса 'supplier_part_id' и 'date_start' обязательны.")

    supplier_part_id, supplier_part_id_error = _parse_positive_int(supplier_part_id_raw, "supplier_part_id")
    if supplier_part_id_error:
        return supplier_part_id_error
    date_start, date_error = _parse_iso_date(date_start_raw, "date_start")
    if date_error:
        return date_error

    exists = _price_pair_date_exists(supplier_part_id, date_start)
    return JsonResponse(
        {
            "supplier_part_id": supplier_part_id,
            "date_start": date_start.isoformat(),
            "is_unique": not exists,
        }
    )

@csrf_exempt
@api_permission_required(GET="suppliers.view_purchase", POST="suppliers.add_purchase")
def purchases_collection_view(request: HttpRequest):
    """
    Purchase collection endpoint:
    - POST: создать поставку с автоматическим определением цены
    - GET: список поставок с optional-фильтрами:
      supplier_part_id, supplier_id, part_id
    """
    if request.method == "POST":
        payload = _read_json_body(request)
        cleaned_payload, error = _validate_purchase_payload(payload)
        if error:
            return error

        supplier_part, supplier_part_error = _get_supplier_part_or_404(cleaned_payload["supplier_part_id"])
        if supplier_part_error:
            return supplier_part_error

        # Определяем актуальную цену на дату поставки
        actual_price, price_error = _get_actual_price_for_date(
            supplier_part.id,
            cleaned_payload["purchase_date"]
        )
        if price_error:
            return price_error

        purchase = Purchase(
            supplier_part_id=supplier_part.id,
            purchase_date=cleaned_payload["purchase_date"],
            quantity=cleaned_payload["quantity"],
            price=actual_price,
        )
        try:
            purchase.full_clean()
        except ValidationError as exc:
            return _validation_error_response(exc)
        try:
            purchase.save()
        except IntegrityError as exc:
            return _integrity_error_response(exc)

        purchase = Purchase.objects.select_related(
            "supplier_part",
            "supplier_part__supplier",
            "supplier_part__part",
        ).get(id=purchase.id)
        return JsonResponse(_purchase_to_dict(purchase), status=201)

    if request.method == "GET":
        queryset = Purchase.objects.select_related(
            "supplier_part",
            "supplier_part__supplier",
            "supplier_part__part",
        ).all()

        supplier_part_id_raw = request.GET.get("supplier_part_id")
        supplier_id_raw = request.GET.get("supplier_id")
        part_id_raw = request.GET.get("part_id")

        if supplier_part_id_raw is not None:
            supplier_part_id, supplier_part_id_error = _parse_positive_int(supplier_part_id_raw, "supplier_part_id")
            if supplier_part_id_error:
                return supplier_part_id_error
            queryset = queryset.filter(supplier_part_id=supplier_part_id)

        if supplier_id_raw is not None:
            supplier_id, supplier_id_error = _parse_positive_int(supplier_id_raw, "supplier_id")
            if supplier_id_error:
                return supplier_id_error
            queryset = queryset.filter(supplier_part__supplier_id=supplier_id)

        if part_id_raw is not None:
            part_id, part_id_error = _parse_positive_int(part_id_raw, "part_id")
            if part_id_error:
                return part_id_error
            queryset = queryset.filter(supplier_part__part_id=part_id)

        data = [_purchase_to_dict(item) for item in queryset]
        return JsonResponse(data, safe=False)

    return _method_not_allowed(["GET", "POST"])


@api_permission_required(GET="suppliers.view_purchase")
def purchase_detail_view(request: HttpRequest, purchase_id: int):
    """
    Purchase detail endpoint:
    - GET: получить поставку по id
    """
    if request.method != "GET":
        return _method_not_allowed(["GET"])

    purchase, error = _get_purchase_or_404(purchase_id)
    if error:
        return error

    return JsonResponse(_purchase_to_dict(purchase))


@api_permission_required(GET="suppliers.view_purchase")
def purchases_by_supplier_part_view(request: HttpRequest, supplier_part_id: int):
    """Список поставок для конкретной связи supplier_part."""
    if request.method != "GET":
        return _method_not_allowed(["GET"])

    supplier_part, error = _get_supplier_part_or_404(supplier_part_id)
    if error:
        return error

    purchases = (
        Purchase.objects.select_related("supplier_part", "supplier_part__supplier", "supplier_part__part")
        .filter(supplier_part_id=supplier_part.id)
        .order_by("-purchase_date", "id")
    )
    data = [_purchase_to_dict(item) for item in purchases]
    return JsonResponse(data, safe=False)
