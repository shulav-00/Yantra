from decimal import Decimal
from rest_framework.exceptions import ValidationError
from apps.cart.services import validate_selection


def snapshot_cart(cart):
    lines = list(cart.items.prefetch_related("options"))
    if not lines:
        raise ValidationError("Cart is empty.")
    snapshots = []
    total = Decimal("0.00")
    for line in lines:
        item, options = validate_selection(cart, line.menu_item_id, [o.pk for o in line.options.all()])
        unit = item.price + sum((o.price_delta for o in options), Decimal("0.00"))
        line_total = unit * line.quantity
        snapshots.append((line, item, options, unit, line_total))
        total += line_total
    return snapshots, total
