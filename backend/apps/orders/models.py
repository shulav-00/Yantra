import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "Pending payment"
        CONFIRMED = "confirmed", "Confirmed"
        ACCEPTED = "accepted", "Accepted"
        PREPARING = "preparing", "Preparing"
        READY = "ready", "Ready"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cart = models.OneToOneField("cart.Cart", on_delete=models.PROTECT, related_name="order")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                             on_delete=models.PROTECT, related_name="orders")
    guest_token_hash = models.CharField(max_length=64, blank=True)
    food_truck = models.ForeignKey("foodtrucks.FoodTruck", on_delete=models.PROTECT, related_name="orders")
    truck_name = models.CharField(max_length=150)
    pickup_location = models.CharField(max_length=250, blank=True)
    collection_number = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_PAYMENT)
    total = models.DecimalField(max_digits=20, decimal_places=2)
    currency = models.CharField(max_length=3, default="AUD")
    expected_ready_at = models.DateTimeField(null=True, blank=True)
    cancellation_requested = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(total__gte=0), name="order_nonnegative_total"),
            models.CheckConstraint(condition=(Q(user__isnull=False, guest_token_hash="") |
                (Q(user__isnull=True) & ~Q(guest_token_hash=""))), name="order_exactly_one_identity"),
        ]
        indexes = [models.Index(fields=["food_truck", "status", "created_at"]),
                   models.Index(fields=["status", "expires_at"])]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="items")
    menu_item = models.ForeignKey("menu.MenuItem", on_delete=models.PROTECT)
    name = models.CharField(max_length=150)
    quantity = models.PositiveIntegerField()
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    unit_price = models.DecimalField(max_digits=15, decimal_places=2)
    line_total = models.DecimalField(max_digits=18, decimal_places=2)
    special_instructions = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(quantity__gte=1, quantity__lte=99,
            base_price__gte=0, unit_price__gte=0, line_total__gte=0), name="order_valid_line")]


class OrderItemOption(models.Model):
    item = models.ForeignKey(OrderItem, on_delete=models.PROTECT, related_name="options")
    option = models.ForeignKey("menu.ModifierOption", on_delete=models.PROTECT)
    name = models.CharField(max_length=150)
    group_name = models.CharField(max_length=150)
    price_delta = models.DecimalField(max_digits=10, decimal_places=2)


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="history")
    previous_status = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=20, choices=Order.Status.choices)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class OrderEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="events")
    kind = models.CharField(max_length=50)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)
