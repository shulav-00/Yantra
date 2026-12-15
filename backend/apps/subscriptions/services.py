from decimal import Decimal, ROUND_HALF_UP
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from apps.accounts.roles import Role
from apps.accounts.services import has_role, is_platform_admin
from apps.foodtrucks.models import FoodTruck
from .models import SubscriptionPlan, Subscription, UsageSession, BillingRecord


CURRENT = [Subscription.Status.ACTIVE, Subscription.Status.PENDING]


def current_subscription(*, truck=None, user=None):
    if (truck is None) == (user is None):
        raise ValueError("Provide exactly one subscription subject.")
    subject = {"food_truck": truck} if truck is not None else {"user": user}
    return Subscription.objects.filter(status__in=CURRENT, **subject).select_related("plan").first()


@transaction.atomic
def subscribe(*, actor, plan_id, truck=None, user=None):
    from apps.foodtrucks.services import can_manage
    if (truck is None) == (user is None):
        raise ValidationError("Choose exactly one subscription subject.")
    if truck is not None:
        truck = FoodTruck.objects.select_for_update().get(pk=truck.pk)
        if not can_manage(actor, truck):
            raise PermissionDenied("Cannot manage this truck.")
        if truck.is_open:
            raise ValidationError("Close the truck before changing its subscription.")
        audience = SubscriptionPlan.Audience.TRUCK
    else:
        user = get_user_model().objects.select_for_update().get(pk=user.pk)
        if not is_platform_admin(actor) and (actor.pk != user.pk or not has_role(actor, Role.CUSTOMER)):
            raise PermissionDenied("Cannot subscribe on behalf of this user.")
        if not has_role(user, Role.CUSTOMER):
            raise ValidationError("An active customer account is required.")
        audience = SubscriptionPlan.Audience.CUSTOMER
    plan = SubscriptionPlan.objects.select_for_update().filter(pk=plan_id, is_active=True, audience=audience).first()
    if plan is None:
        raise ValidationError("Plan is unavailable or unsuitable for this subscriber.")
    existing = current_subscription(truck=truck, user=user)
    if existing:
        if existing.plan_id == plan.pk:
            return existing, False
        raise ValidationError("Cancel the current subscription before choosing another.")
    if truck is not None:
        ensure_catalogue_fits(truck, plan)
    # Hourly is postpaid; no upfront charge. Monthly paid plans await verified payment.
    status = Subscription.Status.PENDING if plan.billing_model == SubscriptionPlan.Billing.MONTHLY else Subscription.Status.ACTIVE
    return Subscription.objects.create(plan=plan, food_truck=truck, user=user, status=status,
                                       agreed_rate=plan.rate, billing_model=plan.billing_model), True


@transaction.atomic
def cancel(*, actor, subscription):
    from apps.foodtrucks.services import can_manage
    # Same lock order as truck opening and subscription creation.
    if subscription.food_truck_id:
        truck = FoodTruck.objects.select_for_update().get(pk=subscription.food_truck_id)
        if not can_manage(actor, truck):
            raise PermissionDenied("Cannot manage this truck.")
        if truck.is_open:
            raise ValidationError("Close the truck before cancelling.")
    else:
        get_user_model().objects.select_for_update().get(pk=subscription.user_id)
        if not is_platform_admin(actor) and (actor.pk != subscription.user_id or not has_role(actor, Role.CUSTOMER)):
            raise PermissionDenied("Cannot manage this subscription.")
    subscription = Subscription.objects.select_for_update().get(pk=subscription.pk)
    if subscription.status != Subscription.Status.CANCELLED:
        subscription.status = Subscription.Status.CANCELLED
        subscription.cancelled_at = timezone.now()
        subscription.save(update_fields=["status", "cancelled_at"])
    return subscription


def start_usage(truck, *, now=None):
    """Caller must hold the truck row lock inside an atomic transaction."""
    sub = current_subscription(truck=truck)
    if sub is None or sub.status != Subscription.Status.ACTIVE:
        raise ValidationError("An active food truck subscription is required to open.")
    ensure_catalogue_fits(truck, sub.plan)
    session, _ = UsageSession.objects.get_or_create(
        food_truck=truck, ended_at=None,
        defaults={"subscription": sub, "started_at": now or timezone.now(),
                  "hourly_rate": sub.agreed_rate},
    )
    return session


def end_usage(truck, *, now=None):
    """Caller must hold the truck row lock. Settlement is recorded once."""
    session = UsageSession.objects.select_for_update().filter(food_truck=truck, ended_at__isnull=True).first()
    if session is None:
        return None
    end = max(now or timezone.now(), session.started_at)
    delta = end - session.started_at
    seconds = delta.days * 86400 + delta.seconds
    amount = (Decimal(seconds) * session.hourly_rate / Decimal(3600)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)
    session.ended_at = end
    session.save(update_fields=["ended_at"])
    return BillingRecord.objects.create(usage_session=session, billable_seconds=seconds, amount=amount)


def check_catalogue_limit(truck, *, kind):
    """Only subscribed trucks are subject to configured quotas; drafts may be prepared before subscribing."""
    from apps.menu.models import Menu, MenuItem
    sub = current_subscription(truck=truck)
    if sub is None or sub.status != Subscription.Status.ACTIVE:
        return
    if kind == "menu":
        limit = sub.plan.max_menus
        count = Menu.objects.filter(food_truck=truck).count()
    elif kind == "item":
        limit = sub.plan.max_menu_items
        count = MenuItem.objects.filter(category__menu__food_truck=truck).count()
    else:
        raise ValueError("Unknown catalogue quota")
    if limit is not None and count >= limit:
        raise ValidationError("Subscription catalogue limit reached.")


def ensure_catalogue_fits(truck, plan):
    """Drafts may be created before enrolment, but cannot bypass plan quotas."""
    from apps.menu.models import Menu, MenuItem
    if plan.max_menus is not None and Menu.objects.filter(food_truck=truck).count() > plan.max_menus:
        raise ValidationError("Existing catalogue exceeds plan menu limit.")
    if plan.max_menu_items is not None and MenuItem.objects.filter(category__menu__food_truck=truck).count() > plan.max_menu_items:
        raise ValidationError("Existing catalogue exceeds plan item limit.")
