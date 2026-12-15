import hmac
from rest_framework.exceptions import NotFound
from apps.cart.services import token_hash
from apps.accounts.roles import Role
from apps.accounts.services import has_role
from apps.foodtrucks.services import managed_trucks
from .models import Order


def customer_orders(user):
    if not has_role(user, Role.CUSTOMER):
        return Order.objects.none()
    return Order.objects.filter(user=user)


def customer_order(request, pk, *, lock=False):
    qs = Order.objects
    if lock:
        qs = qs.select_for_update()
    if request.user.is_authenticated:
        if not has_role(request.user, Role.CUSTOMER):
            raise NotFound("Order not found.")
        order = qs.filter(pk=pk, user=request.user).first()
    else:
        token = request.headers.get("X-Order-Token", "")
        order = qs.filter(pk=pk, user__isnull=True).first()
        if not token or len(token) > 128 or not order or not hmac.compare_digest(
                order.guest_token_hash, token_hash(token)):
            raise NotFound("Order not found.")
    if order is None:
        raise NotFound("Order not found.")
    return order


def managed_orders(user):
    return Order.objects.filter(food_truck__in=managed_trucks(user)).exclude(
        status__in=[Order.Status.PENDING_PAYMENT, Order.Status.EXPIRED])
