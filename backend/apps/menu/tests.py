from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from apps.accounts.roles import Role
from apps.accounts.services import assign_role, register_customer
from apps.foodtrucks.services import create_truck
from .models import Menu, MenuCategory, MenuItem, ModifierGroup, ModifierOption

BASE = "/api/v1/menu/"


class MenuAPITests(APITestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username="admin", password="test-password")
        self.owner = register_customer(username="owner", password="test-password")
        self.other = register_customer(username="other", password="test-password")
        self.customer = register_customer(username="customer", password="test-password")
        for user in (self.owner, self.other):
            assign_role(actor=self.admin, user=user, role=Role.FOOD_TRUCK_OWNER)
        self.truck = create_truck(actor=self.owner, name="Momo Truck", is_active=True)
        self.menu = Menu.objects.create(food_truck=self.truck, created_by=self.owner, name="Lunch", is_active=True)
        self.category = MenuCategory.objects.create(menu=self.menu, name="Momos")
        self.item = MenuItem.objects.create(category=self.category, name="Chicken Momo", price="12.00")
        self.group = ModifierGroup.objects.create(item=self.item, name="Sauce")
        self.option = ModifierOption.objects.create(group=self.group, name="Chilli", price_delta="1.00")

    def test_public_nested_and_hidden_items(self):
        MenuItem.objects.create(category=self.category, name="Sold out", price="5", is_available=False)
        ModifierOption.objects.create(group=self.group, name="Hidden", is_available=False)
        response = self.client.get(BASE + f"trucks/{self.truck.pk}/")
        self.assertEqual(response.status_code, 200)
        items = response.data["results"][0]["categories"][0]["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(len(items[0]["modifier_groups"][0]["options"]), 1)
        self.menu.is_active = False
        self.menu.save()
        self.assertEqual(self.client.get(BASE + f"{self.menu.pk}/").status_code, 404)

    def test_create_hierarchy_and_multiple_menus(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(BASE + f"manage/trucks/{self.truck.pk}/menus/", {"name": "Dinner"}, format="json")
        self.assertEqual(response.status_code, 201)
        mid = response.data["id"]
        self.assertEqual(response.data["created_by"], self.owner.pk)
        response = self.client.post(BASE + f"manage/menus/{mid}/categories/", {"name": "Drinks"}, format="json")
        self.assertEqual(response.status_code, 201)
        response = self.client.post(BASE + f"manage/categories/{response.data['id']}/items/", {"name": "Tea", "price": "3.50"}, format="json")
        self.assertEqual(response.status_code, 201)
        response = self.client.post(BASE + f"manage/items/{response.data['id']}/modifier-groups/", {"name": "Size"}, format="json")
        self.assertEqual(response.status_code, 201)
        response = self.client.post(BASE + f"manage/modifier-groups/{response.data['id']}/options/", {"name": "Large", "price_delta": "1.00"}, format="json")
        self.assertEqual(response.status_code, 201)

    def test_role_and_object_isolation(self):
        url = BASE + f"manage/items/{self.item.pk}/"
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.patch(url, {"price": "1"}, format="json").status_code, 403)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.patch(url, {"price": "1"}, format="json").status_code, 404)
        self.assertEqual(self.client.post(BASE + f"manage/menus/{self.menu.pk}/categories/", {"name": "Denied"}, format="json").status_code, 404)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.patch(url, {"price": "13"}, format="json").status_code, 200)

    def test_validation_and_no_reparenting(self):
        self.client.force_authenticate(self.owner)
        url = BASE + f"manage/items/{self.item.pk}/"
        self.assertEqual(self.client.patch(url, {"price": "-1"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(url, {"category": self.category.pk}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(BASE + f"manage/modifier-groups/{self.group.pk}/", {"min_selections": 3}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(BASE + f"manage/options/{self.option.pk}/", {"price_delta": "-1"}, format="json").status_code, 400)

    def test_inactive_truck_hides_menu(self):
        self.truck.is_active = False
        self.truck.save()
        self.assertEqual(self.client.get(BASE + f"{self.menu.pk}/").status_code, 404)
