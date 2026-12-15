from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.utils import timezone
from apps.orders.models import OrderEvent

CUSTOMER_EVENTS = {"order.created", "order.confirmed", "order.accepted", "order.preparing",
                   "order.ready", "order.completed", "order.cancelled", "order.expired",
                   "order.cancellation_requested"}
TRUCK_EVENTS = CUSTOMER_EVENTS - {"order.created", "order.expired"}


def publish_batch(limit=100):
    """Poll committed outbox rows. Retry on transport failure; delivery may duplicate."""
    count = 0
    for _ in range(limit):
        with transaction.atomic():
            event = OrderEvent.objects.select_for_update().filter(
                published_at__isnull=True).order_by("created_at", "pk").first()
            if event is None:
                break
            if event.kind in CUSTOMER_EVENTS:
                message = {"type": "order.event", "event_id": str(event.pk),
                           "event": event.kind, "order_id": str(event.order_id),
                           "occurred_at": event.created_at.isoformat()}
                layer = get_channel_layer()
                async_to_sync(layer.group_send)(f"order.{event.order_id}",
                                                {"type": "order.event", "message": message})
                if event.kind in TRUCK_EVENTS and not (
                    event.kind == "order.cancelled" and event.payload.get("previous_status") == "pending_payment"
                ):
                    if event.order.history.filter(status="confirmed").exists():
                        async_to_sync(layer.group_send)(f"truck.{event.order.food_truck_id}",
                                                        {"type": "order.event", "message": message})
            event.published_at = timezone.now()
            event.save(update_fields=["published_at"])
            count += 1
    return count
