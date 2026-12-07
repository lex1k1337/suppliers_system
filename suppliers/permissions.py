from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse

from .models import Part, PriceHistory, Purchase, Supplier, SupplierPart


ADMIN_GROUP_NAME = "Администратор"
MANAGER_GROUP_NAME = "Менеджер по закупкам"
VIEWER_GROUP_NAME = "Пользователь просмотра"

DOMAIN_MODELS = (Supplier, Part, SupplierPart, PriceHistory, Purchase)
ADMIN_MANAGED_MODELS = (User, Group)


def _permission_codenames_for_model(model, actions: tuple[str, ...]) -> list[str]:
    model_name = model._meta.model_name
    return [f"{action}_{model_name}" for action in actions]


def _permissions_for_model(model, actions: tuple[str, ...]) -> list[Permission]:
    content_type = ContentType.objects.get_for_model(model)
    codenames = _permission_codenames_for_model(model, actions)
    return list(
        Permission.objects.filter(
            content_type=content_type,
            codename__in=codenames,
        )
    )


def create_or_update_role_groups() -> None:
    admin_group, _ = Group.objects.get_or_create(name=ADMIN_GROUP_NAME)
    manager_group, _ = Group.objects.get_or_create(name=MANAGER_GROUP_NAME)
    viewer_group, _ = Group.objects.get_or_create(name=VIEWER_GROUP_NAME)

    admin_permissions: list[Permission] = []
    manager_permissions: list[Permission] = []
    viewer_permissions: list[Permission] = []

    for model in DOMAIN_MODELS:
        admin_permissions.extend(_permissions_for_model(model, ("view", "add", "change", "delete")))
        manager_permissions.extend(_permissions_for_model(model, ("view", "add", "change")))
        viewer_permissions.extend(_permissions_for_model(model, ("view",)))

    for model in ADMIN_MANAGED_MODELS:
        admin_permissions.extend(_permissions_for_model(model, ("view", "add", "change", "delete")))

    admin_group.permissions.set(admin_permissions)
    manager_group.permissions.set(manager_permissions)
    viewer_group.permissions.set(viewer_permissions)


def sync_staff_status_for_user(user: User) -> None:
    should_be_staff = user.is_superuser or user.groups.filter(name=ADMIN_GROUP_NAME).exists()
    if user.is_staff != should_be_staff:
        user.is_staff = should_be_staff
        user.save(update_fields=["is_staff"])


def web_permission_required(permission: str):
    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def wrapped_view(request, *args, **kwargs):
            if not request.user.has_perm(permission):
                raise PermissionDenied
            return view_func(request, *args, **kwargs)

        return wrapped_view

    return decorator


def api_permission_required(**permission_by_method: str):
    normalized_permissions = {method.upper(): permission for method, permission in permission_by_method.items()}

    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return JsonResponse({"error": "Authentication required."}, status=401)

            required_permission = normalized_permissions.get(request.method)
            if required_permission and not request.user.has_perm(required_permission):
                return JsonResponse({"error": "Permission denied."}, status=403)

            return view_func(request, *args, **kwargs)

        return wrapped_view

    return decorator
