from datetime import timedelta
from unittest import skipUnless
from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken
from apps.accounts.services import register_customer
from apps.cart.models import Cart
from apps.foodtrucks.services import create_truck
from apps.orders.models import Order
from config.asgi import application


@skipUnless(settings.REDIS_URL, "Requires shared Redis")
class BrowserTicketTests(TransactionTestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username="root", password="test-password")
        self.buyer = register_customer(username="buyer", password="test-password")
        self.other = register_customer(username="other", password="test-password")
        self.truck = create_truck(actor=self.admin, name="Truck")
        cart = Cart.objects.create(user=self.buyer, food_truck=self.truck, status="converted")
        self.order = Order.objects.create(cart=cart, user=self.buyer, food_truck=self.truck,
            truck_name="Truck", total="10.00", expires_at=timezone.now()+timedelta(minutes=15))

    def ticket(self, user, kind, pk):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer "+str(AccessToken.for_user(user)))
        return client.post("/api/v1/realtime/ticket/", {"kind": kind, "resource_id": str(pk)}, format="json")

    def socket(self, ticket, path):
        return WebsocketCommunicator(application, path, headers=[(b"origin", b"http://localhost")],
                                     subprotocols=["yantra.v1", "ticket."+ticket])

    def test_single_use_ticket(self):
        response = self.ticket(self.buyer, "order", self.order.pk)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response["Cache-Control"], "no-store")
        ticket = response.data["ticket"]
        path = f"/ws/v1/orders/{self.order.pk}/"
        async def run():
            first = self.socket(ticket, path)
            self.assertEqual(await first.connect(), (True, "yantra.v1"))
            self.assertEqual((await first.receive_json_from())["type"], "subscribed")
            second = self.socket(ticket, path)
            self.assertFalse((await second.connect())[0])
            await second.disconnect()
            await first.disconnect()
        async_to_sync(run)()

    def test_wrong_owner_denied(self):
        self.assertEqual(self.ticket(self.other, "order", self.order.pk).status_code, 404)
        self.assertEqual(self.ticket(self.other, "truck", self.truck.pk).status_code, 404)

    def test_wrong_resource_denied(self):
        ticket = self.ticket(self.admin, "truck", self.truck.pk).data["ticket"]
        async def run():
            socket = self.socket(ticket, f"/ws/v1/orders/{self.order.pk}/")
            self.assertFalse((await socket.connect())[0])
            await socket.disconnect()
        async_to_sync(run)()
