from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from apps.accounts.roles import Role
from apps.accounts.services import has_role, is_platform_admin
from .models import FoodTruck, FoodTruckMembership


def managed_trucks(user):
    if is_platform_admin(user):
        return FoodTruck.objects.all()
    if has_role(user, Role.FOOD_TRUCK_OWNER):
        return FoodTruck.objects.filter(memberships__user=user)
    return FoodTruck.objects.none()


def can_manage(user, truck):
    return managed_trucks(user).filter(pk=truck.pk).exists()


@transaction.atomic
def create_truck(*, actor, **data):
    if not has_role(actor, Role.FOOD_TRUCK_OWNER):
        raise PermissionDenied("Food truck owner role required.")
    if data.get("is_open"):
        raise ValidationError("Create the truck closed, then subscribe before opening.")
    truck = FoodTruck.objects.create(created_by=actor, **data)
    FoodTruckMembership.objects.create(food_truck=truck, user=actor)
    return truck


@transaction.atomic
def update_truck(*, actor, truck, **data):
    truck = FoodTruck.objects.select_for_update().get(pk=truck.pk)
    if not can_manage(actor, truck):
        raise PermissionDenied("Cannot manage this food truck.")
    if set(data) - {"name", "description", "location", "is_active", "is_open", "auto_accept_orders"}:
        raise ValidationError("Unsupported update fields.")
    was_open = truck.is_open
    for field, value in data.items():
        setattr(truck, field, value)
    if not truck.is_active:
        truck.is_open = False
    from apps.subscriptions.services import start_usage, end_usage
    if truck.is_open and not was_open:
        start_usage(truck)
    elif was_open and not truck.is_open:
        end_usage(truck)
    truck.save()
    return truck


@transaction.atomic
def change_membership(*, actor, truck, user, add):
    # Only platform administrators can change membership in this first version.
    if not is_platform_admin(actor):
        raise PermissionDenied("Administrator required.")
    truck = FoodTruck.objects.select_for_update().get(pk=truck.pk)
    if add:
        if not has_role(user, Role.FOOD_TRUCK_OWNER):
            raise ValidationError("Target must be an active food truck owner or administrator.")
        FoodTruckMembership.objects.get_or_create(food_truck=truck, user=user)
    else:
        memberships = truck.memberships.all()
        if memberships.filter(user=user).exists() and memberships.count() <= 1:
            raise ValidationError("A food truck must retain at least one owner.")
        memberships.filter(user=user).delete()
