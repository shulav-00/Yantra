from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework.exceptions import ValidationError
from apps.accounts.services import register_customer
from apps.foodtrucks.services import create_truck
from apps.cart.models import Cart
from apps.orders.models import Order
from apps.subscriptions.models import SubscriptionPlan, Subscription, UsageSession, BillingRecord
from .models import PaymentAccount, Payment, PaymentAttempt, Refund, InvoiceItem, WebhookEvent
from .services import reserve_order_payment, process_event, create_invoice, reserve_invoice_payment

BASE = "/api/v1/payments/"


class PaymentTests(APITestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username="admin", password="test-password")
        self.buyer = register_customer(username="buyer", password="test-password")
        self.other = register_customer(username="other", password="test-password")
        self.truck = create_truck(actor=self.admin, name="Truck", is_active=True)
        self.account = PaymentAccount.objects.create(food_truck=self.truck, provider_account_id="acct_test")
        cart = Cart.objects.create(user=self.buyer, food_truck=self.truck, status="converted")
        self.order = Order.objects.create(cart=cart, user=self.buyer, food_truck=self.truck,
            truck_name="Truck", total="26.00", expires_at=timezone.now()+__import__("datetime").timedelta(minutes=15))

    def event(self, payment, account="acct_test", amount=2600):
        return {"id":"evt_test", "type":"payment_intent.succeeded", "account":account,
                "data":{"object":{"id":"pi_test", "status":"succeeded", "amount_received":amount,
                 "currency":"aud", "livemode":False, "metadata":{"yantra_payment":str(payment.pk)}}}}

    def test_direct_charge_and_idempotency(self):
        payment = reserve_order_payment(self.order.pk)
        self.assertEqual(payment.account_id, "acct_test")
        self.assertEqual(reserve_order_payment(self.order.pk).pk, payment.pk)
        PaymentAttempt.objects.create(payment=payment, provider_intent_id="pi_test")
        process_event(self.event(payment))
        process_event(self.event(payment))
        self.order.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(self.order.status, "confirmed")
        self.assertEqual(payment.status, "succeeded")
        self.assertEqual(WebhookEvent.objects.count(), 1)

    def test_mismatch_rejected(self):
        payment = reserve_order_payment(self.order.pk)
        PaymentAttempt.objects.create(payment=payment, provider_intent_id="pi_test")
        for event in [self.event(payment, account="acct_wrong"), self.event(payment, amount=1)]:
            with self.assertRaises(ValidationError):
                process_event(event)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "pending_payment")

    def test_late_success_refund(self):
        payment = reserve_order_payment(self.order.pk)
        PaymentAttempt.objects.create(payment=payment, provider_intent_id="pi_test")
        Order.objects.filter(pk=self.order.pk).update(status="cancelled")
        process_event(self.event(payment))
        payment.refresh_from_db()
        self.assertEqual(payment.status, "review")
        self.assertEqual(Refund.objects.get(payment=payment).amount, Decimal("26.00"))

    def test_invoice_separate_and_no_duplicate_records(self):
        plan = SubscriptionPlan.objects.create(name="Hourly", audience="truck", billing_model="hourly", rate="1.50")
        sub = Subscription.objects.create(plan=plan, food_truck=self.truck, agreed_rate="1.50", billing_model="hourly")
        session = UsageSession.objects.create(subscription=sub, food_truck=self.truck,
            started_at=timezone.now(), ended_at=timezone.now(), hourly_rate="1.50")
        BillingRecord.objects.create(usage_session=session, billable_seconds=21600, amount="9.00")
        invoice = create_invoice(self.admin, self.truck)
        self.assertEqual(invoice.total, Decimal("9.00"))
        with self.assertRaises(ValidationError):
            create_invoice(self.admin, self.truck)
        payment = reserve_invoice_payment(self.admin, invoice.pk)
        self.assertEqual(payment.account_id, "")
        PaymentAttempt.objects.create(payment=payment, provider_intent_id="pi_test")
        process_event(self.event(payment, account="", amount=900))
        invoice.refresh_from_db()
        self.assertIsNotNone(invoice.paid_at)

    def test_order_access(self):
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.post(BASE+f"orders/{self.order.pk}/").status_code,404)

    def test_unsigned_webhook(self):
        from django.test import override_settings
        with override_settings(STRIPE_SECRET_KEY="sk_test_example", STRIPE_WEBHOOK_SECRET="whsec_test"):
            self.assertEqual(self.client.post(BASE+"webhooks/stripe/", {}, format="json").status_code,400)
