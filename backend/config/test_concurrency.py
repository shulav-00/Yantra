"""PostgreSQL concurrency regressions using independent database connections."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from types import SimpleNamespace
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection, connections, close_old_connections, transaction
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.services import register_customer
from apps.cart.models import Cart, CartItem
from apps.foodtrucks.services import create_truck, update_truck
from apps.menu.models import Menu, MenuCategory, MenuItem
from apps.orders.models import Order, OrderEvent, OrderStatusHistory
from apps.orders.services.checkout_service import checkout
from apps.orders.services.cancellation_service import request_cancellation
from apps.orders.services.order_service import owner_action
from apps.payments.models import Payment, PaymentAccount, PaymentAttempt, Refund, WebhookEvent
from apps.payments.services import reserve_order_payment, process_event
from apps.subscriptions.models import SubscriptionPlan, UsageSession, BillingRecord
from apps.subscriptions.services import subscribe


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row locking")
class ConcurrentWorkflowTests(TransactionTestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username="root", password="test-password")
        self.buyer = register_customer(username="buyer", password="test-password")
        self.truck = create_truck(actor=self.admin, name="Truck", is_active=True)
        plan = SubscriptionPlan.objects.create(name="Hourly", audience="truck", billing_model="hourly", rate="1.50")
        subscribe(actor=self.admin, truck=self.truck, plan_id=plan.pk)
        self.truck = update_truck(actor=self.admin, truck=self.truck, is_open=True)
        menu = Menu.objects.create(food_truck=self.truck, created_by=self.admin, name="Lunch", is_active=True)
        category = MenuCategory.objects.create(menu=menu, name="Lunch")
        self.item = MenuItem.objects.create(category=category, name="Momo", price="12.00")
        self.cart = Cart.objects.create(user=self.buyer, food_truck=self.truck)
        CartItem.objects.create(cart=self.cart, menu_item=self.item, quantity=2)
        PaymentAccount.objects.create(food_truck=self.truck, provider_account_id="acct_concurrent")

    def request(self):
        return SimpleNamespace(user=get_user_model().objects.get(pk=self.buyer.pk), headers={})

    def parallel(self, *operations):
        barrier = Barrier(len(operations))
        def worker(operation):
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SET lock_timeout = '8s'")
                    cursor.execute("SET statement_timeout = '15s'")
                barrier.wait(timeout=10)
                return operation()
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=len(operations)) as pool:
            futures = [pool.submit(worker, op) for op in operations]
            return [future.result(timeout=30) for future in futures]

    def checkout(self):
        order, _, created = checkout(self.request(), cart_id=self.cart.pk, expected_total=Decimal("24.00"))
        return order.pk, created

    def payment(self):
        oid, _ = self.checkout()
        payment = reserve_order_payment(oid)
        PaymentAttempt.objects.create(payment=payment, provider_intent_id="pi_concurrent")
        return payment

    def event(self, payment, event_id):
        return {"id": event_id, "type": "payment_intent.succeeded", "account": "acct_concurrent",
                "data": {"object": {"id": "pi_concurrent", "status": "succeeded",
                "amount_received": 2400, "currency": "aud", "livemode": False,
                "metadata": {"yantra_payment": str(payment.pk)}}}}

    def test_duplicate_checkout(self):
        a, b = self.parallel(self.checkout, self.checkout)
        self.assertEqual(a[0], b[0])
        self.assertEqual(sorted([a[1], b[1]]), [False, True])
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(OrderEvent.objects.filter(kind="order.created").count(), 1)

    def test_duplicate_webhook(self):
        payment = self.payment()
        event = self.event(payment, "evt_same")
        self.parallel(lambda: process_event(event), lambda: process_event(event))
        self.assertEqual(WebhookEvent.objects.count(), 1)
        self.assertEqual(OrderEvent.objects.filter(kind="order.confirmed").count(), 1)

    def test_distinct_webhooks_same_payment(self):
        payment = self.payment()
        self.parallel(lambda: process_event(self.event(payment, "evt_a")),
                      lambda: process_event(self.event(payment, "evt_b")))
        self.assertEqual(WebhookEvent.objects.count(), 2)
        self.assertEqual(OrderEvent.objects.filter(kind="order.confirmed").count(), 1)

    def test_payment_and_cancellation(self):
        payment = self.payment()
        self.parallel(lambda: process_event(self.event(payment, "evt_race")),
                      lambda: request_cancellation(self.request(), payment.order_id))
        order = Order.objects.get(pk=payment.order_id)
        payment.refresh_from_db()
        self.assertEqual(order.status, "cancelled")
        self.assertIn(payment.status, ("review", "succeeded"))
        self.assertTrue(Refund.objects.filter(payment=payment).exists() or
                        OrderEvent.objects.filter(order=order, kind="order.refund_requested").exists())
        self.assertLessEqual(OrderEvent.objects.filter(order=order, kind="order.confirmed").count(), 1)

    def test_duplicate_owner_accept(self):
        payment = self.payment()
        process_event(self.event(payment, "evt_accept"))
        def accept():
            actor = get_user_model().objects.get(pk=self.admin.pk)
            return owner_action(actor=actor, order_id=payment.order_id, action="accept").status
        self.assertEqual(self.parallel(accept, accept), ["accepted", "accepted"])
        self.assertEqual(OrderStatusHistory.objects.filter(order_id=payment.order_id, status="accepted").count(), 1)

    def test_duplicate_close(self):
        def close():
            actor = get_user_model().objects.get(pk=self.admin.pk)
            return update_truck(actor=actor, truck=self.truck, is_open=False).is_open
        self.assertEqual(self.parallel(close, close), [False, False])
        self.assertEqual(UsageSession.objects.count(), 1)
        self.assertEqual(BillingRecord.objects.count(), 1)

    def test_close_and_checkout(self):
        def buy():
            try:
                return self.checkout()[0]
            except ValidationError:
                return None
        def close():
            actor = get_user_model().objects.get(pk=self.admin.pk)
            update_truck(actor=actor, truck=self.truck, is_open=False)
        oid, _ = self.parallel(buy, close)
        self.truck.refresh_from_db()
        self.assertFalse(self.truck.is_open)
        self.assertEqual(Order.objects.count(), int(oid is not None))
        with self.assertRaises(ValidationError):
            # A new active cart cannot be checked out once closure is committed.
            cart = Cart.objects.create(user=self.buyer, food_truck=self.truck) if oid else self.cart
            checkout(self.request(), cart_id=cart.pk, expected_total=Decimal("24.00"))
