from datetime import timedelta
from decimal import Decimal
from django.db import transaction, IntegrityError
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from apps.accounts.services import is_platform_admin
from apps.foodtrucks.models import FoodTruck
from apps.foodtrucks.services import can_manage
from apps.orders.models import Order, OrderEvent
from apps.orders.services.order_service import confirm_verified_payment
from apps.subscriptions.models import BillingRecord
from .models import Payment, PaymentAttempt, PaymentAccount, Invoice, InvoiceItem, Refund, WebhookEvent, PaymentEventReceipt
from .providers.factory import get_provider
from .providers.stripe_provider import minor_units


@transaction.atomic
def register_account(actor, truck, account_id):
    if not is_platform_admin(actor):
        raise NotFound()
    truck = FoodTruck.objects.select_for_update().get(pk=truck.pk)
    account = get_provider().retrieve_account(account_id)
    if account["id"] != account_id or account.get("country") != "AU":
        raise ValidationError("Expected an Australian connected account.")
    existing = PaymentAccount.objects.filter(food_truck=truck).first()
    if existing and existing.provider_account_id != account_id:
        raise ValidationError("Account replacement requires manual reconciliation.")
    try:
        with transaction.atomic():
            record, _ = PaymentAccount.objects.update_or_create(food_truck=truck, defaults={
                "provider_account_id": account_id, "charges_enabled": bool(account["charges_enabled"]),
                "payouts_enabled": bool(account["payouts_enabled"])})
    except IntegrityError as exc:
        raise ValidationError("Connected account already assigned.") from exc
    return record


@transaction.atomic
def reserve_order_payment(order_id):
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status != Order.Status.PENDING_PAYMENT or order.expires_at <= timezone.now():
        raise ValidationError("Order is no longer payable.")
    if order.total == 0:
        raise ValidationError("Zero-total settlement is not enabled.")
    account = PaymentAccount.objects.filter(food_truck=order.food_truck).first()
    if not account:
        raise ValidationError("Food truck payment account not configured.")
    payment, _ = Payment.objects.get_or_create(order=order, defaults={
        "account_id": account.provider_account_id, "amount": order.total, "currency": order.currency})
    return payment


@transaction.atomic
def create_invoice(actor, truck):
    truck = FoodTruck.objects.select_for_update().get(pk=truck.pk)
    if not is_platform_admin(actor):
        raise NotFound()
    records = list(BillingRecord.objects.filter(usage_session__food_truck=truck,
        invoiceitem__isnull=True, amount__gt=0, currency="AUD").order_by("pk"))
    if not records:
        raise ValidationError("No uninvoiced charges.")
    invoice = Invoice.objects.create(food_truck=truck, total=sum((r.amount for r in records), Decimal("0")))
    InvoiceItem.objects.bulk_create([InvoiceItem(invoice=invoice, billing_record=r, amount=r.amount) for r in records])
    return invoice


@transaction.atomic
def reserve_invoice_payment(actor, invoice_id):
    invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
    if not can_manage(actor, invoice.food_truck):
        raise NotFound()
    if invoice.paid_at:
        raise ValidationError("Invoice already paid.")
    payment, _ = Payment.objects.get_or_create(invoice=invoice, defaults={
        "amount": invoice.total, "currency": invoice.currency})
    return payment


@transaction.atomic
def prepare_intent(payment_id):
    # Persist the attempt before provider I/O; never retry creation beyond Stripe's
    # idempotency retention window without manual reconciliation.
    payment = Payment.objects.select_for_update().get(pk=payment_id)
    if payment.status != Payment.Status.PENDING:
        raise ValidationError("Payment is not pending.")
    if payment.order_id and not Order.objects.filter(pk=payment.order_id, status=Order.Status.PENDING_PAYMENT, expires_at__gt=timezone.now()).exists():
        raise ValidationError("Order is no longer payable.")
    attempt, _ = PaymentAttempt.objects.get_or_create(payment=payment)
    return attempt


def initiate(payment):
    provider = get_provider()
    if payment.account_id:
        account = provider.retrieve_account(payment.account_id)
        if not account.get("charges_enabled") or not account.get("payouts_enabled"):
            raise ValidationError("Food truck payment account not ready.")
    attempt = prepare_intent(payment.pk)
    if attempt.provider_intent_id:
        intent = provider.retrieve_intent(payment, attempt.provider_intent_id)
    else:
        if attempt.created_at < timezone.now() - timedelta(hours=23):
            raise ValidationError("Payment attempt requires reconciliation.")
        intent = provider.create_intent(payment)
        with transaction.atomic():
            locked = PaymentAttempt.objects.select_for_update().get(pk=attempt.pk)
            if locked.provider_intent_id and locked.provider_intent_id != intent["id"]:
                raise ValidationError("Conflicting payment intent.")
            locked.provider_intent_id = intent["id"]
            locked.save(update_fields=["provider_intent_id"])
    return {"payment_id": str(payment.pk), "client_secret": intent["client_secret"],
            "connected_account": payment.account_id or None}


@transaction.atomic
def apply_success(payment_id, intent, account_id):
    # Global lock order: truck -> order -> payment. Invoice -> payment for invoices.
    initial = Payment.objects.select_related("order").get(pk=payment_id)
    if initial.order_id:
        FoodTruck.objects.select_for_update().get(pk=initial.order.food_truck_id)
        Order.objects.select_for_update().get(pk=initial.order_id)
    else:
        Invoice.objects.select_for_update().get(pk=initial.invoice_id)
    payment = Payment.objects.select_for_update().get(pk=payment_id)
    attempt = PaymentAttempt.objects.select_for_update().filter(payment=payment).first()
    if not attempt or account_id != payment.account_id or intent.get("livemode") or (
        intent.get("metadata", {}).get("yantra_payment") != str(payment.pk)) or (
        intent.get("status") != "succeeded" or intent.get("amount_received") != minor_units(payment.amount)
        or intent.get("currency") != payment.currency.lower()):
        raise ValidationError("Payment verification mismatch.")
    if attempt.provider_intent_id not in (None, intent["id"]):
        raise ValidationError("Unexpected provider intent.")
    if not attempt.provider_intent_id:
        attempt.provider_intent_id = intent["id"]
        attempt.save(update_fields=["provider_intent_id"])
    if payment.status in (Payment.Status.SUCCEEDED, Payment.Status.REVIEW):
        return
    if payment.order_id:
        try:
            confirm_verified_payment(payment.order_id, amount=payment.amount, currency=payment.currency)
        except ValidationError:
            payment.status = Payment.Status.REVIEW
            Refund.objects.get_or_create(payment=payment, defaults={"amount": payment.amount})
        else:
            payment.status = Payment.Status.SUCCEEDED
    else:
        Invoice.objects.filter(pk=payment.invoice_id, paid_at__isnull=True).update(paid_at=timezone.now())
        payment.status = Payment.Status.SUCCEEDED
    payment.save(update_fields=["status"])


@transaction.atomic
def process_event(event):
    receipt, created = WebhookEvent.objects.get_or_create(provider_event_id=event["id"], defaults={
        "kind": event["type"], "account_id": event.get("account") or ""})
    if not created:
        return
    if event["type"] != "payment_intent.succeeded":
        return
    intent = event["data"]["object"]
    payment_id = intent.get("metadata", {}).get("yantra_payment")
    if not payment_id:
        return
    try:
        payment = Payment.objects.filter(pk=payment_id).first()
    except (ValueError, DjangoValidationError):
        return
    if payment is None:
        return
    apply_success(payment.pk, intent, event.get("account") or "")


def reconcile_payment(payment):
    attempt = PaymentAttempt.objects.filter(payment=payment).first()
    if not attempt:
        with transaction.atomic():
            locked = Payment.objects.select_for_update().get(pk=payment.pk)
            if not PaymentAttempt.objects.filter(payment=locked).exists():
                Payment.objects.filter(pk=locked.pk, status=Payment.Status.PENDING).update(status=Payment.Status.CANCELLED)
                return
        attempt = PaymentAttempt.objects.get(payment=payment)
    if not attempt.provider_intent_id:
        raise ValidationError("Unresolved creation attempt; reconcile before cancellation.")
    provider = get_provider()
    intent = provider.retrieve_intent(payment, attempt.provider_intent_id)
    if intent["status"] == "succeeded":
        apply_success(payment.pk, intent, payment.account_id)
        return
    if payment.order.status in (Order.Status.CANCELLED, Order.Status.EXPIRED):
        if intent["status"] != "canceled":
            intent = provider.cancel_intent(payment, intent["id"])
        if intent["status"] == "canceled":
            Payment.objects.filter(pk=payment.pk, status=Payment.Status.PENDING).update(status=Payment.Status.CANCELLED)
        else:
            raise ValidationError("Cancellation not confirmed.")


def process_order_event(event):
    payment = Payment.objects.filter(order=event.order).first()
    if payment:
        reconcile_payment(payment)
        payment.refresh_from_db()
        if payment.status in (Payment.Status.SUCCEEDED, Payment.Status.REVIEW):
            Refund.objects.get_or_create(payment=payment, defaults={"amount": payment.amount})
    PaymentEventReceipt.objects.get_or_create(event=event)


def process_refund(record):
    payment = record.payment
    attempt = payment.attempt
    provider = get_provider()
    if record.provider_refund_id:
        result = provider.retrieve_refund(payment, record.provider_refund_id)
    else:
        # Refuse blind re-creation after the provider idempotency window.
        if record.created_at < timezone.now() - timedelta(hours=23):
            raise ValidationError("Refund requires manual reconciliation before creation.")
        result = provider.refund(payment, attempt.provider_intent_id)
    if result.get("payment_intent") != attempt.provider_intent_id or result.get("amount") != minor_units(record.amount):
        raise ValidationError("Refund mismatch.")
    Refund.objects.filter(pk=record.pk).update(provider_refund_id=result["id"], status=result["status"])
