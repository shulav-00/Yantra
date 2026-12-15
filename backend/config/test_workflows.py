"""Cross-domain HTTP workflows; only external Stripe network calls are mocked."""
import hashlib
import hmac
import json
import time
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from apps.cart.models import GuestSession
from apps.orders.models import Order, OrderEvent
from apps.payments.models import Payment, PaymentAttempt, Refund, Invoice, InvoiceItem
from apps.subscriptions.models import BillingRecord, UsageSession

BASE = "/api/v1/"
PASSWORD = "Yantra-integration-784!unique"
PLATFORM_SECRET = "whsec_integration_platform"
CONNECT_SECRET = "whsec_integration_connect"


@override_settings(STRIPE_SECRET_KEY="sk_test_integration",
                   STRIPE_WEBHOOK_SECRET=PLATFORM_SECRET,
                   STRIPE_CONNECT_WEBHOOK_SECRET=CONNECT_SECRET)
class WorkflowTests(APITestCase):
    def expect(self, response, code):
        self.assertEqual(response.status_code, code, getattr(response, "data", None))
        return getattr(response, "data", None)

    def post(self, client, path, data=None, code=200):
        return self.expect(client.post(BASE + path, data or {}, format="json"), code)

    def login(self, username):
        client = APIClient()
        tokens = self.post(client, "accounts/login/", {"username": username, "password": PASSWORD})
        client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens["access"])
        return client

    def register(self, username):
        return self.post(APIClient(), "accounts/register/",
                         {"username": username, "email": username + "@example.test", "password": PASSWORD}, 201)

    def setUp(self):
        cache.clear()
        get_user_model().objects.create_superuser(username="root", password=PASSWORD)
        self.admin = self.login("root")
        owner = self.register("owner")
        self.register("buyer")
        other = self.register("other")
        for user in (owner, other):
            self.post(self.admin, f"accounts/users/{user['id']}/roles/", {"role": "Food Truck Owner"})
        self.owner = self.login("owner")
        self.buyer = self.login("buyer")
        self.other = self.login("other")
        self.truck = self.post(self.owner, "foodtrucks/manage/", {"name": "Integration Momo", "is_active": True}, 201)["id"]
        self.truck_url = BASE + f"foodtrucks/manage/{self.truck}/"
        plan = self.post(self.admin, "subscriptions/admin/plans/",
                         {"name": "Hourly", "audience": "truck", "billing_model": "hourly", "rate": "1.50"}, 201)
        self.sub = self.post(self.owner, "subscriptions/", {"plan_id": plan["id"], "food_truck_id": self.truck}, 201)["id"]
        menu = self.post(self.owner, f"menu/manage/trucks/{self.truck}/menus/", {"name": "Lunch", "is_active": True}, 201)["id"]
        category = self.post(self.owner, f"menu/manage/menus/{menu}/categories/", {"name": "Momos"}, 201)["id"]
        self.item = self.post(self.owner, f"menu/manage/categories/{category}/items/", {"name": "Chicken", "price": "12.00"}, 201)["id"]
        group = self.post(self.owner, f"menu/manage/items/{self.item}/modifier-groups/", {"name": "Sauce", "min_selections": 1}, 201)["id"]
        self.option = self.post(self.owner, f"menu/manage/modifier-groups/{group}/options/", {"name": "Chilli", "price_delta": "1.00"}, 201)["id"]
        with patch("stripe.Account.retrieve", return_value={"id": "acct_integration", "country": "AU",
                   "charges_enabled": True, "payouts_enabled": True}):
            self.post(self.admin, f"payments/admin/trucks/{self.truck}/account/", {"account_id": "acct_integration"})
        self.started = timezone.now()
        with patch("apps.subscriptions.services.timezone.now", return_value=self.started):
            self.expect(self.owner.patch(self.truck_url, {"is_open": True}, format="json"), 200)

    def checkout(self, client):
        catalogue = self.expect(client.get(BASE + f"menu/trucks/{self.truck}/"), 200)
        self.assertEqual(catalogue["results"][0]["categories"][0]["items"][0]["id"], self.item)
        cart = self.post(client, "cart/", {"food_truck_id": self.truck}, 201)["id"]
        self.post(client, f"cart/{cart}/items/", {"menu_item_id": self.item, "quantity": 2, "option_ids": [self.option]}, 201)
        quote = self.expect(client.get(BASE + f"cart/{cart}/"), 200)["quote"]
        self.assertEqual(quote["subtotal"], "26.00")
        self.assertTrue(quote["checkout_eligible"])
        return self.post(client, "orders/checkout/", {"cart_id": cart, "expected_total": quote["subtotal"]}, 201)

    def initiate(self, client, path, intent_id, account=None, amount=2600):
        with patch("stripe.Account.retrieve", return_value={"charges_enabled": True, "payouts_enabled": True}), patch(
            "stripe.PaymentIntent.create", return_value={"id": intent_id, "client_secret": intent_id + "_secret_test"}
        ) as create:
            result = self.post(client, path)
            kwargs = create.call_args.kwargs
            self.assertEqual(kwargs.get("stripe_account"), account)
            self.assertEqual(kwargs["amount"], amount)
            self.assertEqual(kwargs["currency"], "aud")
            self.assertNotIn("application_fee_amount", kwargs)
            self.assertNotIn("transfer_data", kwargs)
            self.assertTrue(kwargs["idempotency_key"])
        self.assertEqual(result["connected_account"], account)
        payment = Payment.objects.get(pk=result["payment_id"])
        self.assertEqual(payment.attempt.provider_intent_id, intent_id)
        return payment

    def intent(self, payment, amount=None):
        return {"id": payment.attempt.provider_intent_id, "object": "payment_intent", "status": "succeeded",
                "amount_received": int(payment.amount * 100) if amount is None else amount,
                "currency": "aud", "livemode": False, "metadata": {"yantra_payment": str(payment.pk)}}

    def webhook(self, payment, event_id, amount=None, valid=True):
        event = {"id": event_id, "object": "event", "type": "payment_intent.succeeded",
                 "livemode": False, "data": {"object": self.intent(payment, amount)}}
        if payment.account_id:
            event["account"] = payment.account_id
        payload = json.dumps(event, separators=(",", ":")).encode()
        timestamp = int(time.time())
        secret = CONNECT_SECRET if payment.account_id else PLATFORM_SECRET
        digest = hmac.new(secret.encode(), str(timestamp).encode() + b"." + payload, hashlib.sha256).hexdigest()
        signature = f"t={timestamp},v1={digest if valid else 'invalid'}"
        route = "stripe-connect/" if payment.account_id else "stripe/"
        return APIClient().post(BASE + "payments/webhooks/" + route, payload,
                                content_type="application/json", HTTP_STRIPE_SIGNATURE=signature)

    def test_registered_purchase_to_collection(self):
        order = self.checkout(self.buyer)
        oid = order["id"]
        self.expect(self.other.get(BASE + f"orders/{oid}/"), 404)
        self.post(self.owner, f"orders/manage/{oid}/accept/", code=404)
        payment = self.initiate(self.buyer, f"payments/orders/{oid}/", "pi_registered", "acct_integration")
        self.expect(self.webhook(payment, "evt_bad_sig", valid=False), 400)
        self.expect(self.webhook(payment, "evt_bad_amount", amount=1), 400)
        self.assertEqual(Order.objects.get(pk=oid).status, "pending_payment")
        self.expect(self.webhook(payment, "evt_registered"), 200)
        self.expect(self.webhook(payment, "evt_registered"), 200)
        self.assertEqual(OrderEvent.objects.filter(order_id=oid, kind="order.confirmed").count(), 1)
        self.post(self.other, f"orders/manage/{oid}/accept/", code=404)
        for action, state in (("accept", "accepted"), ("prepare", "preparing"), ("ready", "ready"), ("complete", "completed")):
            self.assertEqual(self.post(self.owner, f"orders/manage/{oid}/{action}/")["status"], state)
        self.assertEqual(self.expect(self.buyer.get(BASE + f"orders/{oid}/"), 200)["status"], "completed")
        self.assertEqual(self.expect(self.buyer.get(BASE + f"payments/orders/{oid}/"), 200)["status"], "succeeded")

    def test_guest_payment_and_paid_rejection_refund(self):
        guest = APIClient()
        token = self.post(guest, "cart/guest/", code=201)["guest_token"]
        guest.credentials(HTTP_X_GUEST_TOKEN=token)
        order = self.checkout(guest)
        oid = order["id"]
        guest.credentials(HTTP_X_ORDER_TOKEN=order["guest_order_token"])
        GuestSession.objects.update(expires_at=timezone.now())
        self.expect(APIClient().get(BASE + f"orders/{oid}/"), 404)
        payment = self.initiate(guest, f"payments/orders/{oid}/", "pi_guest", "acct_integration")
        self.expect(self.webhook(payment, "evt_guest"), 200)
        self.post(self.owner, f"orders/manage/{oid}/reject/", {"reason": "Sold out"})
        with patch("stripe.PaymentIntent.retrieve", return_value=self.intent(payment)), patch(
            "stripe.Refund.create", return_value={"id": "re_guest", "payment_intent": "pi_guest", "amount": 2600, "status": "succeeded"}
        ) as refund:
            call_command("process_payment_events")
            call_command("process_payment_events")
            self.assertEqual(refund.call_count, 1)
            self.assertEqual(refund.call_args.kwargs["stripe_account"], "acct_integration")
        result = self.expect(guest.get(BASE + f"payments/orders/{oid}/"), 200)
        self.assertEqual(result["refund"]["status"], "succeeded")
        self.assertEqual(Refund.objects.get(payment=payment).amount, Decimal("26.00"))

    def test_hourly_usage_to_platform_invoice(self):
        with patch("apps.subscriptions.services.timezone.now", return_value=self.started + timedelta(hours=6)):
            self.expect(self.owner.patch(self.truck_url, {"is_open": False}, format="json"), 200)
            self.expect(self.owner.patch(self.truck_url, {"is_open": False}, format="json"), 200)
        self.assertEqual(UsageSession.objects.count(), 1)
        self.assertEqual(BillingRecord.objects.get().amount, Decimal("9.00"))
        self.post(self.owner, f"payments/admin/trucks/{self.truck}/invoice/", code=403)
        invoice = self.post(self.admin, f"payments/admin/trucks/{self.truck}/invoice/", code=201)
        self.assertEqual(invoice["total"], "9.00")
        self.post(self.admin, f"payments/admin/trucks/{self.truck}/invoice/", code=400)
        self.assertEqual(InvoiceItem.objects.count(), 1)
        path = f"payments/invoices/{invoice['id']}/"
        self.post(self.other, path, code=404)
        payment = self.initiate(self.owner, path, "pi_invoice", amount=900)
        self.expect(self.webhook(payment, "evt_invoice"), 200)
        self.expect(self.webhook(payment, "evt_invoice"), 200)
        self.assertIsNotNone(Invoice.objects.get(pk=invoice["id"]).paid_at)
        self.assertEqual(self.expect(self.owner.get(BASE + path), 200)["status"], "succeeded")

    def test_expired_order_late_payment_refunded(self):
        order = self.checkout(self.buyer)
        payment = self.initiate(self.buyer, f"payments/orders/{order['id']}/", "pi_late", "acct_integration")
        Order.objects.filter(pk=order["id"]).update(expires_at=timezone.now() - timedelta(seconds=1))
        call_command("expire_orders")
        self.expect(self.webhook(payment, "evt_late"), 200)
        self.assertEqual(Order.objects.get(pk=order["id"]).status, "expired")
        payment.refresh_from_db()
        self.assertEqual(payment.status, "review")
        with patch("stripe.PaymentIntent.retrieve", return_value=self.intent(payment)), patch(
            "stripe.Refund.create", return_value={"id": "re_late", "payment_intent": "pi_late", "amount": 2600, "status": "succeeded"}
        ):
            call_command("process_payment_events")
        self.assertEqual(Refund.objects.get(payment=payment).status, "succeeded")

    def test_unpaid_cancellation_cancels_provider_intent(self):
        order = self.checkout(self.buyer)
        payment = self.initiate(self.buyer, f"payments/orders/{order['id']}/", "pi_cancel", "acct_integration")
        self.post(self.buyer, f"orders/{order['id']}/cancel/")
        with patch("stripe.PaymentIntent.retrieve", return_value={"id": "pi_cancel", "status": "requires_payment_method"}), patch(
            "stripe.PaymentIntent.cancel", return_value={"id": "pi_cancel", "status": "canceled"}
        ) as cancel:
            call_command("process_payment_events")
            call_command("process_payment_events")
            self.assertEqual(cancel.call_count, 1)
        payment.refresh_from_db()
        self.assertEqual(payment.status, "cancelled")
        self.assertFalse(Refund.objects.filter(payment=payment).exists())
