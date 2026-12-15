import hashlib
import hmac
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from apps.cart.models import Cart
from apps.cart.services import identity, token_hash, ensure_truck
from apps.foodtrucks.models import FoodTruck
from ..models import Order, OrderItem, OrderItemOption, OrderStatusHistory
from ..events import emit
from .pricing_service import snapshot_cart


def guest_order_token(order_id, guest_token):
    # Deterministic per-order secret enables retries without storing a plaintext token.
    return hmac.new(settings.SECRET_KEY.encode(), f"order-access:{order_id}:{guest_token}".encode(),
                    hashlib.sha256).hexdigest()


@transaction.atomic
def checkout(request, *, cart_id, expected_total):
    owner = identity(request, lock=True)
    cart = Cart.objects.select_for_update().filter(pk=cart_id, **owner).first()
    if cart is None:
        raise NotFound("Cart not found.")
    existing = Order.objects.filter(cart=cart).first()
    if existing:
        if existing.total != expected_total:
            raise ValidationError("Existing order has a different total.")
        token = guest_order_token(existing.pk, request.headers.get("X-Guest-Token", "")) if not existing.user_id else None
        if token and not hmac.compare_digest(token_hash(token), existing.guest_token_hash):
            raise ValidationError("Order token cannot be reissued.")
        return existing, token, False
    if cart.status != Cart.Status.ACTIVE:
        raise ValidationError("Cart is not active.")
    # Catalogue writers and truck opening/closing share this lock.
    truck = FoodTruck.objects.select_for_update().get(pk=cart.food_truck_id)
    cart.food_truck = truck
    ensure_truck(truck)
    snapshots, total = snapshot_cart(cart)
    if expected_total != total:
        raise ValidationError({"expected_total": "Price changed. Review your cart again.", "current_total": str(total)})
    order = Order(cart=cart, user=cart.user, food_truck=truck, truck_name=truck.name,
                  pickup_location=truck.location, total=total, expires_at=timezone.now() + timedelta(minutes=15))
    token = None
    if not order.user_id:
        token = guest_order_token(order.pk, request.headers["X-Guest-Token"])
        order.guest_token_hash = token_hash(token)
    order.save()
    for line, item, options, unit, line_total in snapshots:
        snapshot = OrderItem.objects.create(order=order, menu_item=item, name=item.name,
            quantity=line.quantity, base_price=item.price, unit_price=unit, line_total=line_total,
            special_instructions=line.special_instructions)
        OrderItemOption.objects.bulk_create([OrderItemOption(item=snapshot, option=o, name=o.name,
            group_name=o.group.name, price_delta=o.price_delta) for o in options])
    cart.status = Cart.Status.CONVERTED
    cart.save(update_fields=["status", "updated_at"])
    OrderStatusHistory.objects.create(order=order, status=order.status, actor=order.user)
    emit(order, "order.created")
    return order, token, True
