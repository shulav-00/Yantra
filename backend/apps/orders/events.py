from .models import OrderEvent


def emit(order, kind, **payload):
    # Persist in the same transaction as the business transition.
    return OrderEvent.objects.create(order=order, kind=kind, payload={
        "order_id": str(order.pk), "food_truck_id": order.food_truck_id,
        "status": order.status, **payload,
    })
