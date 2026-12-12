from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, F


class SubscriptionPlan(models.Model):
    class Audience(models.TextChoices):
        TRUCK = "truck", "Food truck"
        CUSTOMER = "customer", "Customer"

    class Billing(models.TextChoices):
        HOURLY = "hourly", "Hourly"
        MONTHLY = "monthly", "Monthly"
        FREE = "free", "Free"

    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    audience = models.CharField(max_length=10, choices=Audience.choices)
    billing_model = models.CharField(max_length=10, choices=Billing.choices)
    rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"),
                               validators=[MinValueValidator(Decimal("0"))])
    is_active = models.BooleanField(default=True)
    features = models.JSONField(default=dict, blank=True)
    max_menus = models.PositiveIntegerField(null=True, blank=True)
    max_menu_items = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(rate__gte=0), name="subscription_nonnegative_rate"),
            models.CheckConstraint(
                condition=(Q(audience="truck", billing_model__in=["hourly", "free"]) |
                           Q(audience="customer", billing_model__in=["monthly", "free"])),
                name="subscription_valid_audience_billing"),
            models.CheckConstraint(condition=(Q(billing_model="free", rate=0) |
                                               Q(billing_model__in=["hourly", "monthly"], rate__gt=0)),
                                   name="subscription_valid_billing_rate"),
        ]

    def __str__(self):
        return self.name


class Subscription(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        CANCELLED = "cancelled", "Cancelled"

    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name="subscriptions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                             on_delete=models.PROTECT, related_name="subscriptions")
    food_truck = models.ForeignKey("foodtrucks.FoodTruck", null=True, blank=True,
                                   on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    agreed_rate = models.DecimalField(max_digits=10, decimal_places=2)
    billing_model = models.CharField(max_length=10, choices=SubscriptionPlan.Billing.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=(Q(user__isnull=False, food_truck__isnull=True) |
                                               Q(user__isnull=True, food_truck__isnull=False)),
                                   name="subscription_exactly_one_subject"),
            models.UniqueConstraint(fields=["food_truck"], condition=Q(status__in=["active", "pending"], food_truck__isnull=False),
                                    name="subscription_one_current_truck"),
            models.UniqueConstraint(fields=["user"], condition=Q(status__in=["active", "pending"], user__isnull=False),
                                    name="subscription_one_current_user"),
        ]


class UsageSession(models.Model):
    subscription = models.ForeignKey(Subscription, on_delete=models.PROTECT, related_name="usage_sessions")
    food_truck = models.ForeignKey("foodtrucks.FoodTruck", on_delete=models.PROTECT, related_name="usage_sessions")
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    hourly_rate = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["food_truck"], condition=Q(ended_at__isnull=True),
                                    name="subscription_one_open_usage_session"),
            models.CheckConstraint(condition=Q(ended_at__isnull=True) | Q(ended_at__gte=F("started_at")),
                                   name="subscription_usage_valid_times"),
        ]


class BillingRecord(models.Model):
    usage_session = models.OneToOneField(UsageSession, on_delete=models.PROTECT, related_name="billing_record")
    billable_seconds = models.PositiveBigIntegerField()
    amount = models.DecimalField(max_digits=20, decimal_places=2)
    currency = models.CharField(max_length=3, default="AUD")
    created_at = models.DateTimeField(auto_now_add=True)
