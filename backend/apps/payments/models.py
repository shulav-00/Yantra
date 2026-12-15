import uuid
from django.db import models
from django.db.models import Q


class PaymentAccount(models.Model):
    food_truck = models.OneToOneField("foodtrucks.FoodTruck", on_delete=models.PROTECT, related_name="payment_account")
    provider_account_id = models.CharField(max_length=100, unique=True)
    charges_enabled = models.BooleanField(default=False)
    payouts_enabled = models.BooleanField(default=False)


class Invoice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    food_truck = models.ForeignKey("foodtrucks.FoodTruck", on_delete=models.PROTECT)
    total = models.DecimalField(max_digits=20, decimal_places=2)
    currency = models.CharField(max_length=3, default="AUD")
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="items")
    billing_record = models.OneToOneField("subscriptions.BillingRecord", on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=20, decimal_places=2)


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        CANCELLED = "cancelled", "Cancelled"
        REVIEW = "review", "Needs reconciliation"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.OneToOneField("orders.Order", null=True, blank=True, on_delete=models.PROTECT)
    invoice = models.OneToOneField(Invoice, null=True, blank=True, on_delete=models.PROTECT)
    account_id = models.CharField(max_length=100, blank=True)
    amount = models.DecimalField(max_digits=20, decimal_places=2)
    currency = models.CharField(max_length=3, default="AUD")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(order__isnull=False, invoice__isnull=True) |
                Q(order__isnull=True, invoice__isnull=False), name="payment_one_obligation"),
            models.CheckConstraint(condition=Q(amount__gte=0), name="payment_nonnegative"),
        ]


class PaymentAttempt(models.Model):
    payment = models.OneToOneField(Payment, on_delete=models.PROTECT, related_name="attempt")
    provider_intent_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Refund(models.Model):
    payment = models.OneToOneField(Payment, on_delete=models.PROTECT, related_name="refund")
    provider_refund_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    amount = models.DecimalField(max_digits=20, decimal_places=2)
    status = models.CharField(max_length=30, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)


class WebhookEvent(models.Model):
    provider_event_id = models.CharField(max_length=100, unique=True)
    kind = models.CharField(max_length=100)
    account_id = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class PaymentEventReceipt(models.Model):
    event = models.OneToOneField("orders.OrderEvent", on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
