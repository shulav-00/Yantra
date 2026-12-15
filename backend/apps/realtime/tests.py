from datetime import timedelta
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken
from apps.accounts.services import register_customer
from apps.cart.models import Cart, GuestSession
from apps.cart.services import token_hash
from apps.foodtrucks.services import create_truck
from apps.orders.models import Order, OrderEvent, OrderStatusHistory
from apps.realtime.dispatcher import publish_batch
from config.asgi import application


class RealtimeTests(TransactionTestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username="root", password="test-password")
        self.buyer = register_customer(username="buyer", password="test-password")
        self.other = register_customer(username="other", password="test-password")
        self.truck = create_truck(actor=self.admin, name="Truck")
        cart = Cart.objects.create(user=self.buyer, food_truck=self.truck, status="converted")
        self.order = Order.objects.create(cart=cart, user=self.buyer, food_truck=self.truck,
            truck_name="Truck", total="10.00", expires_at=timezone.now()+timedelta(minutes=15))
        self.order_path = f"/ws/v1/orders/{self.order.pk}/"
        self.truck_path = f"/ws/v1/trucks/{self.truck.pk}/orders/"

    def socket(self, path, user=None, token=None):
        headers = [(b"origin", b"http://localhost")]
        if user:
            headers.append((b"authorization", ("Bearer "+str(AccessToken.for_user(user))).encode()))
        if token:
            headers.append((b"x-order-token", token.encode()))
        return WebsocketCommunicator(application, path, headers=headers)

    def test_customer_and_truck_authorization(self):
        async def run():
            buyer, other, admin, stranger = await database_sync_to_async(lambda: (
                self.socket(self.order_path, self.buyer), self.socket(self.order_path, self.other),
                self.socket(self.truck_path, self.admin), self.socket(self.truck_path, self.other)))()
            for client in (buyer, admin):
                self.assertTrue((await client.connect())[0])
                self.assertEqual((await client.receive_json_from())["type"], "subscribed")
            for client in (other, stranger):
                self.assertFalse((await client.connect())[0])
            for client in (buyer, other, admin, stranger):
                await client.disconnect()
        async_to_sync(run)()

    def test_committed_event_delivery(self):
        OrderStatusHistory.objects.create(order=self.order, status="confirmed")
        event = OrderEvent.objects.create(order=self.order, kind="order.confirmed", payload={"status":"confirmed"})
        async def run():
            buyer, admin = await database_sync_to_async(lambda: (self.socket(self.order_path, self.buyer),
                self.socket(self.truck_path, self.admin)))()
            for client in (buyer, admin):
                self.assertTrue((await client.connect())[0])
                await client.receive_json_from()
            self.assertEqual(await database_sync_to_async(publish_batch)(), 1)
            for client in (buyer, admin):
                data = await client.receive_json_from(timeout=5)
                self.assertEqual(data["event_id"], str(event.pk))
                self.assertEqual(data["event"], "order.confirmed")
                self.assertNotIn("payload", data)
                await client.disconnect()
        async_to_sync(run)()
        event.refresh_from_db()
        self.assertIsNotNone(event.published_at)

    def test_unpaid_event_not_sent_to_truck(self):
        OrderEvent.objects.create(order=self.order, kind="order.created")
        async def run():
            admin = await database_sync_to_async(self.socket)(self.truck_path, self.admin)
            self.assertTrue((await admin.connect())[0])
            await admin.receive_json_from()
            await database_sync_to_async(publish_batch)()
            self.assertTrue(await admin.receive_nothing(timeout=0.2))
            await admin.disconnect()
        async_to_sync(run)()

    def test_guest_order_access(self):
        guest = GuestSession.objects.create(token_hash=token_hash("cart"), expires_at=timezone.now()+timedelta(days=1))
        cart = Cart.objects.create(guest_session=guest, food_truck=self.truck, status="converted")
        order = Order.objects.create(cart=cart, guest_token_hash=token_hash("order-secret"),
            food_truck=self.truck, truck_name="Truck", total="10.00", expires_at=timezone.now()+timedelta(minutes=15))
        async def run():
            path = f"/ws/v1/orders/{order.pk}/"
            good = self.socket(path, token="order-secret")
            bad = self.socket(path, token="wrong")
            self.assertTrue((await good.connect())[0])
            await good.receive_json_from()
            self.assertFalse((await bad.connect())[0])
            await good.disconnect()
            await bad.disconnect()
        async_to_sync(run)()

    def test_no_client_mutation(self):
        async def run():
            buyer = await database_sync_to_async(self.socket)(self.order_path, self.buyer)
            self.assertTrue((await buyer.connect())[0])
            await buyer.receive_json_from()
            await buyer.send_json_to({"type":"accept"})
            self.assertEqual((await buyer.receive_output())["code"], 4400)
            await buyer.disconnect()
        async_to_sync(run)()


    def test_dispatch_failure_keeps_event_retryable(self):
        from unittest.mock import patch
        event = OrderEvent.objects.create(order=self.order, kind="order.created")
        with patch("apps.realtime.dispatcher.get_channel_layer", side_effect=RuntimeError("unavailable")):
            with self.assertRaises(RuntimeError):
                publish_batch()
        event.refresh_from_db()
        self.assertIsNone(event.published_at)
        self.assertEqual(publish_batch(), 1)
        event.refresh_from_db()
        self.assertIsNotNone(event.published_at)

    def test_revoked_access_blocks_delivery(self):
        async def run():
            buyer = await database_sync_to_async(self.socket)(self.order_path, self.buyer)
            self.assertTrue((await buyer.connect())[0])
            await buyer.receive_json_from()
            await database_sync_to_async(get_user_model().objects.filter(pk=self.buyer.pk).update)(is_active=False)
            await database_sync_to_async(OrderEvent.objects.create)(order_id=self.order.pk, kind="order.created")
            await database_sync_to_async(publish_batch)()
            self.assertEqual((await buyer.receive_output(timeout=5))["code"], 4403)
            await buyer.disconnect()
        async_to_sync(run)()

    def test_payment_notification_and_reconnect_rest(self):
        from apps.payments.models import PaymentAccount, Payment, PaymentAttempt
        from apps.payments.services import process_event
        from rest_framework.test import APIClient
        PaymentAccount.objects.create(food_truck=self.truck, provider_account_id="acct_realtime")
        payment = Payment.objects.create(order=self.order, account_id="acct_realtime", amount="10.00", currency="AUD")
        PaymentAttempt.objects.create(payment=payment, provider_intent_id="pi_realtime")
        event = {"id":"evt_realtime", "type":"payment_intent.succeeded", "account":"acct_realtime",
                 "data":{"object":{"id":"pi_realtime", "status":"succeeded", "amount_received":1000,
                 "currency":"aud", "livemode":False, "metadata":{"yantra_payment":str(payment.pk)}}}}
        async def run():
            buyer = await database_sync_to_async(self.socket)(self.order_path, self.buyer)
            admin = await database_sync_to_async(self.socket)(self.truck_path, self.admin)
            for client in (buyer, admin):
                self.assertTrue((await client.connect())[0])
                await client.receive_json_from()
            await database_sync_to_async(process_event)(event)
            await database_sync_to_async(publish_batch)()
            for client in (buyer, admin):
                self.assertEqual((await client.receive_json_from(timeout=5))["event"], "order.confirmed")
                await client.disconnect()
            # Owner accepts while customer is offline.
            def accept():
                client = APIClient()
                client.force_authenticate(self.admin)
                return client.post(f"/api/v1/orders/manage/{self.order.pk}/accept/", {}, format="json").status_code
            self.assertEqual(await database_sync_to_async(accept)(), 200)
            await database_sync_to_async(publish_batch)()
            buyer = await database_sync_to_async(self.socket)(self.order_path, self.buyer)
            self.assertTrue((await buyer.connect())[0])
            self.assertEqual((await buyer.receive_json_from())["instruction"], "refresh_rest")
            def refresh():
                client = APIClient()
                client.force_authenticate(self.buyer)
                response = client.get(f"/api/v1/orders/{self.order.pk}/")
                return response.status_code, response.data["status"]
            self.assertEqual(await database_sync_to_async(refresh)(), (200, "accepted"))
            await buyer.disconnect()
        async_to_sync(run)()
