from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from apps.foodtrucks.models import FoodTruck
from apps.foodtrucks.services import can_manage
from ..models import Order, OrderStatusHistory
from ..events import emit

S = Order.Status
TRANSITIONS = {
    S.PENDING_PAYMENT: {S.CONFIRMED, S.CANCELLED, S.EXPIRED},
    S.CONFIRMED: {S.ACCEPTED, S.CANCELLED},
    S.ACCEPTED: {S.PREPARING, S.CANCELLED},
    S.PREPARING: {S.READY, S.CANCELLED},
    S.READY: {S.COMPLETED},
}


def transition(order, target, *, actor=None, reason=""):
    """Internal helper: caller must lock order within an atomic transaction."""
    if order.status == target:
        return order
    if target not in TRANSITIONS.get(order.status, set()):
        raise ValidationError("Invalid order status transition.")
    previous = order.status
    order.status = target
    if target in (S.CANCELLED, S.COMPLETED):
        order.cancellation_requested = False
    order.save(update_fields=["status", "expected_ready_at", "cancellation_requested", "updated_at"])
    OrderStatusHistory.objects.create(order=order, previous_status=previous, status=target,
                                      actor=actor, reason=reason)
    emit(order, "order." + target, previous_status=previous)
    if target == S.CANCELLED:
        if previous != S.PENDING_PAYMENT:
            emit(order, "order.refund_requested", reason=reason)
        else:
            emit(order, "order.payment_cancel_requested")
    if target == S.EXPIRED:
        emit(order, "order.payment_cancel_requested")
    return order


@transaction.atomic
def confirm_verified_payment(order_id, *, amount, currency):
    """Trusted internal entry point only. Payments must verify provider identity,
    amount, currency, payment uniqueness and settlement before invoking."""
    truck_id = Order.objects.values_list("food_truck_id", flat=True).get(pk=order_id)
    truck = FoodTruck.objects.select_for_update().get(pk=truck_id)
    order = Order.objects.select_for_update().get(pk=order_id)
    if amount != order.total or currency != order.currency:
        raise ValidationError("Payment amount or currency mismatch.")
    if order.status in (S.CONFIRMED, S.ACCEPTED, S.PREPARING, S.READY, S.COMPLETED):
        return order
    if order.status != S.PENDING_PAYMENT or timezone.now() >= order.expires_at:
        # Payment integration must reconcile/refund a late successful charge, not fulfil it.
        raise ValidationError("Order no longer payable; reconcile or refund verified payment.")
    transition(order, S.CONFIRMED)
    if truck.auto_accept_orders and truck.is_active and truck.is_open:
        transition(order, S.ACCEPTED, reason="Automatically accepted")
    return order


@transaction.atomic
def owner_action(*, actor, order_id, action, preparation_minutes=None, reason=""):
    truck_id = Order.objects.filter(pk=order_id).values_list("food_truck_id", flat=True).first()
    if truck_id is None:
        raise NotFound("Order not found.")
    truck = FoodTruck.objects.select_for_update().get(pk=truck_id)
    if not can_manage(actor, truck):
        raise NotFound("Order not found.")
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status in (S.PENDING_PAYMENT, S.EXPIRED):
        raise NotFound("Order not found.")
    targets = {"accept": S.ACCEPTED, "prepare": S.PREPARING, "ready": S.READY,
               "complete": S.COMPLETED, "reject": S.CANCELLED}
    target = targets.get(action)
    if target is None:
        raise NotFound("Unknown action.")
    if action == "accept" and order.status == S.CONFIRMED:
        if preparation_minutes is not None:
            order.expected_ready_at = timezone.now() + timedelta(minutes=preparation_minutes)
    if action == "reject" and not reason:
        raise ValidationError("Cancellation reason required.")
    return transition(order, target, actor=actor, reason=reason)


@transaction.atomic
def expire_order(order_id):
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status == S.PENDING_PAYMENT and order.expires_at <= timezone.now():
        transition(order, S.EXPIRED)
        return True
    return False
