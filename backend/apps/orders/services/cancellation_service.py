from django.db import transaction
from rest_framework.exceptions import ValidationError
from ..models import Order
from ..permissions import customer_order
from ..events import emit
from .order_service import transition


@transaction.atomic
def request_cancellation(request, pk, reason=""):
    order = customer_order(request, pk, lock=True)
    actor = request.user if request.user.is_authenticated else None
    S = Order.Status
    if order.status == S.CANCELLED:
        return order
    if order.status in (S.PENDING_PAYMENT, S.CONFIRMED):
        return transition(order, S.CANCELLED, actor=actor, reason=reason)
    if order.status in (S.ACCEPTED, S.PREPARING):
        if not order.cancellation_requested:
            order.cancellation_requested = True
            order.save(update_fields=["cancellation_requested", "updated_at"])
            emit(order, "order.cancellation_requested", reason=reason)
        return order
    raise ValidationError("Contact support for cancellation or refund assistance.")
