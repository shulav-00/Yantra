from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from apps.accounts.roles import Role
from apps.accounts.services import register_customer, assign_role
from .models import FoodTruck
from .services import create_truck

BASE = "/api/v1/foodtrucks/"


class FoodTruckTests(APITestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username="admin", password="test-password")
        self.owner = register_customer(username="owner", password="test-password")
        self.other = register_customer(username="other", password="test-password")
        self.customer = register_customer(username="customer", password="test-password")
        for user in (self.owner, self.other):
            assign_role(actor=self.admin, user=user, role=Role.FOOD_TRUCK_OWNER)
        self.truck = create_truck(actor=self.owner, name="Momo Truck", is_active=True)
        self.hidden = create_truck(actor=self.other, name="Draft")

    def test_guest_public_access(self):
        response = self.client.get(BASE)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([t["id"] for t in response.data["results"]], [self.truck.pk])
        self.assertEqual(self.client.get(BASE + f"{self.hidden.pk}/").status_code, 404)

    def test_owner_can_create_multiple_trucks(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(BASE + "manage/", {"name": "Burger Truck"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.owner.owned_food_trucks.count(), 2)

    def test_customer_cannot_create(self):
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.post(BASE + "manage/", {"name": "Denied"}, format="json").status_code, 403)

    def test_isolation_and_admin_access(self):
        self.client.force_authenticate(self.other)
        url = BASE + f"manage/{self.truck.pk}/"
        self.assertEqual(self.client.patch(url, {"name": "Denied"}, format="json").status_code, 404)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.patch(url, {"name": "Updated"}, format="json").status_code, 200)

    def test_shared_ownership_and_last_owner(self):
        url = BASE + f"manage/{self.truck.pk}/owners/"
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(url, {"user_id": self.other.pk}, format="json").status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(url, {"user_id": self.owner.pk}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"user_id": self.customer.pk}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"user_id": self.other.pk}, format="json").status_code, 204)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.patch(BASE + f"manage/{self.truck.pk}/", {"name": "Shared"}, format="json").status_code, 200)

    def test_closed_when_inactive(self):
        self.client.force_authenticate(self.owner)
        response = self.client.patch(BASE + f"manage/{self.truck.pk}/", {"is_active": False, "is_open": True}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["is_open"])

    def test_admin_ownership_screen_and_owner_menu_access(self):
        from django.urls import reverse
        url = reverse("admin:foodtrucks_foodtruck_owners", args=[self.truck.pk])
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(url), "Current owners")
        response = self.client.post(url, {"user": self.other.pk, "operation": "add"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.truck.owners.filter(pk=self.other.pk).exists())
        self.client.logout()
        self.client.force_authenticate(self.other)
        result = self.client.post(f"/api/v1/menu/manage/trucks/{self.truck.pk}/menus/",
                                  {"name": "Owner menu", "is_active": True}, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.post(f"/api/v1/menu/manage/trucks/{self.truck.pk}/menus/",
                          {"name":"Denied"}, format="json").status_code, 403)

    def test_admin_ownership_screen_rejects_invalid_assignment(self):
        from django.urls import reverse
        url = reverse("admin:foodtrucks_foodtruck_owners", args=[self.truck.pk])
        self.client.force_login(self.admin)
        response = self.client.post(url, {"user":self.customer.pk,"operation":"add"})
        self.assertContains(response, "Target must be an active food truck owner")
        self.assertFalse(self.truck.owners.filter(pk=self.customer.pk).exists())
        response = self.client.post(url, {"user":self.owner.pk,"operation":"remove"})
        self.assertContains(response, "retain at least one owner")
        self.assertTrue(self.truck.owners.filter(pk=self.owner.pk).exists())

    def test_staff_without_superuser_cannot_manage_ownership(self):
        from django.urls import reverse
        self.owner.is_staff = True
        self.owner.save(update_fields=["is_staff"])
        self.client.force_login(self.owner)
        url = reverse("admin:foodtrucks_foodtruck_owners", args=[self.truck.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, {"user":self.other.pk,"operation":"add"}).status_code, 403)
        self.assertFalse(self.truck.owners.filter(pk=self.other.pk).exists())
