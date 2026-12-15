from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.cache import cache
from rest_framework.test import APITestCase
from apps.accounts.services import register_customer
from apps.foodtrucks.services import create_truck, update_truck
from apps.subscriptions.models import SubscriptionPlan
from apps.subscriptions.services import subscribe
from apps.menu.models import Menu, MenuCategory, MenuItem, ModifierGroup, ModifierOption
from .models import Cart, GuestSession

BASE = "/api/v1/cart/"


class CartTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = get_user_model().objects.create_superuser(username="admin", password="test-password")
        self.user = register_customer(username="buyer", password="test-password")
        self.other = register_customer(username="other", password="test-password")
        self.plan = SubscriptionPlan.objects.create(name="Free test plan", audience="truck", billing_model="free")
        self.truck = self.open_truck("Momo")
        menu = Menu.objects.create(food_truck=self.truck, created_by=self.admin, name="Lunch", is_active=True)
        category = MenuCategory.objects.create(menu=menu, name="Momos")
        self.item = MenuItem.objects.create(category=category, name="Chicken", price="12.00")
        group = ModifierGroup.objects.create(item=self.item, name="Sauce", min_selections=1)
        self.option = ModifierOption.objects.create(group=group, name="Chilli", price_delta="1.00")

    def open_truck(self, name):
        truck = create_truck(actor=self.admin, name=name, is_active=True)
        subscribe(actor=self.admin, plan_id=self.plan.pk, truck=truck)
        return update_truck(actor=self.admin, truck=truck, is_open=True)

    def new_cart(self):
        response = self.client.post(BASE, {"food_truck_id": self.truck.pk}, format="json")
        self.assertIn(response.status_code, (200, 201))
        return response.data["id"]

    def add(self, cid, **extra):
        return self.client.post(BASE + f"{cid}/items/", {
            "menu_item_id": self.item.pk, "quantity": 2, "option_ids": [self.option.pk], **extra
        }, format="json")

    def guest(self):
        token = self.client.post(BASE + "guest/").data["guest_token"]
        self.client.credentials(HTTP_X_GUEST_TOKEN=token)
        return token

    def test_registered_cart_and_pricing(self):
        self.client.force_authenticate(self.user)
        cid = self.new_cart()
        self.assertEqual(cid, self.new_cart())
        self.assertEqual(self.add(cid).status_code, 201)
        quote = self.client.get(BASE + f"{cid}/").data["quote"]
        self.assertEqual(quote["subtotal"], "26.00")
        self.assertTrue(quote["checkout_eligible"])
        self.assertEqual(self.add(cid, price="0.01").status_code, 400)

    def test_guest_isolation_and_merge(self):
        token = self.guest()
        cid = self.new_cart()
        self.assertEqual(self.add(cid).status_code, 201)
        self.guest()
        self.assertEqual(self.client.get(BASE + f"{cid}/").status_code, 404)
        self.client.force_authenticate(self.user)
        target = self.new_cart()
        response = self.client.post(BASE + "merge/", {"guest_token": token}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["cart_ids"], [target])
        self.assertEqual(Cart.objects.get(pk=cid).status, Cart.Status.MERGED)
        self.assertEqual(self.client.get(BASE + f"{target}/").data["quote"]["subtotal"], "26.00")
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_X_GUEST_TOKEN=token)
        self.assertIn(self.client.get(BASE).status_code, (401, 403))

    def test_permissions_and_modifier_validation(self):
        self.client.force_authenticate(self.user)
        cid = self.new_cart()
        self.assertEqual(self.add(cid, option_ids=[]).status_code, 400)
        self.assertEqual(self.add(cid, option_ids=[self.option.pk, self.option.pk]).status_code, 400)
        self.assertEqual(self.add(cid, quantity=0).status_code, 400)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.add(cid).status_code, 404)
        self.assertEqual(self.client.get(BASE + "admin/").status_code, 403)

    def test_updates_removal_and_availability(self):
        self.client.force_authenticate(self.user)
        cid = self.new_cart()
        line = self.add(cid).data["id"]
        url = BASE + f"{cid}/items/{line}/"
        self.assertEqual(self.client.patch(url, {"quantity": 3}, format="json").status_code, 200)
        self.assertEqual(self.client.get(BASE + f"{cid}/").data["quote"]["subtotal"], "39.00")
        self.item.is_available = False
        self.item.save()
        self.assertFalse(self.client.get(BASE + f"{cid}/").data["quote"]["checkout_eligible"])
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_expired_guest(self):
        self.guest()
        GuestSession.objects.update(expires_at=timezone.now())
        self.assertIn(self.client.get(BASE).status_code, (401, 403))

    def test_cross_truck_and_closed_truck(self):
        self.client.force_authenticate(self.user)
        cid = self.new_cart()
        other_truck = self.open_truck("Other")
        menu = Menu.objects.create(food_truck=other_truck, created_by=self.admin, name="Other", is_active=True)
        cat = MenuCategory.objects.create(menu=menu, name="Other")
        other_item = MenuItem.objects.create(category=cat, name="Other", price="5")
        self.assertEqual(self.add(cid, menu_item_id=other_item.pk, option_ids=[]).status_code, 400)
        self.truck = update_truck(actor=self.admin, truck=self.truck, is_open=False)
        self.assertEqual(self.add(cid).status_code, 400)
