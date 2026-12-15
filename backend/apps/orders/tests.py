from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.cache import cache
from django.core.management import call_command
from rest_framework.test import APITestCase
from rest_framework.exceptions import ValidationError
from apps.accounts.services import register_customer, assign_role
from apps.accounts.roles import Role
from apps.foodtrucks.services import create_truck, update_truck
from apps.subscriptions.models import SubscriptionPlan
from apps.subscriptions.services import subscribe
from apps.menu.models import Menu, MenuCategory, MenuItem, ModifierGroup, ModifierOption
from apps.cart.models import Cart, GuestSession
from .models import Order, OrderEvent
from .services.order_service import confirm_verified_payment

BASE = "/api/v1/orders/"


class OrderTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = get_user_model().objects.create_superuser(username="admin", password="test-password")
        self.owner = register_customer(username="owner", password="test-password")
        self.buyer = register_customer(username="buyer", password="test-password")
        self.other = register_customer(username="other", password="test-password")
        for user in (self.owner, self.other):
            assign_role(actor=self.admin, user=user, role=Role.FOOD_TRUCK_OWNER)
        truck = create_truck(actor=self.owner, name="Momo Truck", is_active=True)
        plan = SubscriptionPlan.objects.create(name="Free", audience="truck", billing_model="free")
        subscribe(actor=self.owner, truck=truck, plan_id=plan.pk)
        self.truck = update_truck(actor=self.owner, truck=truck, is_open=True)
        menu = Menu.objects.create(food_truck=truck, created_by=self.owner, name="Lunch", is_active=True)
        cat = MenuCategory.objects.create(menu=menu, name="Momos")
        self.item = MenuItem.objects.create(category=cat, name="Chicken", price="12.00")
        group = ModifierGroup.objects.create(item=self.item, name="Sauce", min_selections=1)
        self.option = ModifierOption.objects.create(group=group, name="Chilli", price_delta="1.00")

    def make_cart(self):
        r = self.client.post("/api/v1/cart/", {"food_truck_id": self.truck.pk}, format="json")
        self.assertIn(r.status_code, (200, 201))
        cid = r.data["id"]
        r = self.client.post(f"/api/v1/cart/{cid}/items/", {"menu_item_id": self.item.pk,
                            "quantity": 2, "option_ids": [self.option.pk]}, format="json")
        self.assertEqual(r.status_code, 201)
        return cid

    def checkout(self, cid, total="26.00"):
        return self.client.post(BASE + "checkout/", {"cart_id": cid, "expected_total": total}, format="json")

    def buyer_order(self):
        self.client.force_authenticate(self.buyer)
        r = self.checkout(self.make_cart())
        self.assertEqual(r.status_code, 201)
        return r.data["id"]

    def pay(self, oid):
        return confirm_verified_payment(oid, amount=Decimal("26.00"), currency="AUD")

    def test_snapshot_and_idempotency(self):
        self.client.force_authenticate(self.buyer)
        cid = self.make_cart()
        self.assertEqual(self.checkout(cid, "25.00").status_code, 400)
        first = self.checkout(cid)
        second = self.checkout(cid)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.data["id"], second.data["id"])
        self.assertEqual(Cart.objects.get(pk=cid).status, Cart.Status.CONVERTED)
        self.item.price = Decimal("20.00")
        self.item.name = "Changed"
        self.item.save()
        r = self.client.get(BASE + first.data["id"] + "/")
        self.assertEqual(r.data["total"], "26.00")
        self.assertEqual(r.data["items"][0]["name"], "Chicken")

    def test_guest_token_survives_cart_expiry(self):
        token = self.client.post("/api/v1/cart/guest/").data["guest_token"]
        self.client.credentials(HTTP_X_GUEST_TOKEN=token)
        cid = self.make_cart()
        r = self.checkout(cid)
        self.assertEqual(r.status_code, 201)
        access = r.data["guest_order_token"]
        self.assertEqual(self.checkout(cid).data["guest_order_token"], access)
        url = BASE + r.data["id"] + "/"
        GuestSession.objects.update(expires_at=timezone.now())
        self.client.credentials()
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.credentials(HTTP_X_ORDER_TOKEN=access)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_manual_lifecycle_and_isolation(self):
        oid = self.buyer_order()
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(BASE + oid + "/").status_code, 404)
        self.client.force_authenticate(self.owner)
        url = BASE + f"manage/{oid}/"
        self.assertEqual(self.client.post(url + "accept/").status_code, 404)
        with self.assertRaises(ValidationError):
            confirm_verified_payment(oid, amount=Decimal("1.00"), currency="AUD")
        self.pay(oid)
        self.pay(oid)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.post(url + "accept/").status_code, 404)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(url + "complete/").status_code, 400)
        for action, status in [("accept", "accepted"), ("prepare", "preparing"),
                               ("ready", "ready"), ("complete", "completed")]:
            r = self.client.post(url + action + "/", {}, format="json")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.data["status"], status)
        self.assertEqual(OrderEvent.objects.filter(order_id=oid, kind="order.confirmed").count(), 1)

    def test_auto_accept(self):
        update_truck(actor=self.owner, truck=self.truck, auto_accept_orders=True)
        oid = self.buyer_order()
        self.assertEqual(self.pay(oid).status, Order.Status.ACCEPTED)

    def test_cancellation_and_refund_event(self):
        oid = self.buyer_order()
        self.pay(oid)
        self.client.force_authenticate(self.owner)
        url = BASE + f"manage/{oid}/"
        self.client.post(url + "accept/", {}, format="json")
        self.client.force_authenticate(self.buyer)
        r = self.client.post(BASE + oid + "/cancel/", {"reason": "Changed plans"}, format="json")
        self.assertTrue(r.data["cancellation_requested"])
        self.client.force_authenticate(self.owner)
        r = self.client.post(url + "reject/", {"reason": "Approved cancellation"}, format="json")
        self.assertEqual(r.data["status"], "cancelled")
        self.assertEqual(OrderEvent.objects.filter(order_id=oid, kind="order.refund_requested").count(), 1)

    def test_expiry_and_late_payment(self):
        oid = self.buyer_order()
        Order.objects.filter(pk=oid).update(expires_at=timezone.now() - timedelta(seconds=1))
        call_command("expire_orders")
        self.assertEqual(Order.objects.get(pk=oid).status, Order.Status.EXPIRED)
        with self.assertRaises(ValidationError):
            self.pay(oid)

    def test_unavailable_checkout(self):
        self.client.force_authenticate(self.buyer)
        cid = self.make_cart()
        self.item.is_available = False
        self.item.save()
        self.assertEqual(self.checkout(cid).status_code, 400)
        self.assertFalse(Order.objects.exists())
