from django.db import transaction
from django.core.exceptions import PermissionDenied, ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError
from django.db.models import Prefetch
from apps.foodtrucks.models import FoodTruck
from apps.foodtrucks.services import can_manage
from .models import Menu, MenuCategory, MenuItem, ModifierGroup, ModifierOption


def truck_for(obj):
    if isinstance(obj, FoodTruck):
        return obj
    if isinstance(obj, Menu):
        return obj.food_truck
    if isinstance(obj, MenuCategory):
        return obj.menu.food_truck
    if isinstance(obj, MenuItem):
        return obj.category.menu.food_truck
    if isinstance(obj, ModifierGroup):
        return obj.item.category.menu.food_truck
    if isinstance(obj, ModifierOption):
        return obj.group.item.category.menu.food_truck
    raise TypeError("Unsupported menu resource")


def lock_and_check(actor, obj):
    truck = FoodTruck.objects.select_for_update().get(pk=truck_for(obj).pk)
    if not can_manage(actor, truck):
        raise PermissionDenied("Cannot manage this food truck.")
    return truck


@transaction.atomic
def create_resource(*, actor, parent, serializer, parent_field):
    truck = lock_and_check(actor, parent)
    from apps.subscriptions.services import check_catalogue_limit
    if parent_field in ("food_truck", "category"):
        try:
            check_catalogue_limit(truck, kind="menu" if parent_field == "food_truck" else "item")
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc
    values = {parent_field: parent}
    if parent_field == "food_truck":
        values["created_by"] = actor
    return serializer.save(**values)


@transaction.atomic
def update_resource(*, actor, serializer):
    lock_and_check(actor, serializer.instance)
    # Refresh after acquiring the shared truck lock to avoid overwriting a concurrent PATCH.
    serializer.instance.refresh_from_db()
    serializer.validate(serializer.validated_data)
    return serializer.save()


def public_menus():
    options = ModifierOption.objects.filter(is_available=True).order_by("pk")
    groups = ModifierGroup.objects.filter(is_active=True).order_by("pk").prefetch_related(
        Prefetch("options", queryset=options, to_attr="public_options")
    )
    items = MenuItem.objects.filter(is_available=True).prefetch_related(
        Prefetch("modifier_groups", queryset=groups, to_attr="public_groups")
    )
    categories = MenuCategory.objects.filter(is_active=True).prefetch_related(
        Prefetch("items", queryset=items, to_attr="public_items")
    )
    return Menu.objects.filter(is_active=True, food_truck__is_active=True).order_by("pk").prefetch_related(
        Prefetch("categories", queryset=categories, to_attr="public_categories")
    )
