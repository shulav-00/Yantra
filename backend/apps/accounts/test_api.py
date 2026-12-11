from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APITestCase
from .services import register_customer

BASE = "/api/v1/accounts/"


class AccountsAPITests(APITestCase):
    def setUp(self):
        cache.clear()
        self.password = "Long-unique-passphrase-783!"
        self.customer = register_customer(username="buyer", password=self.password)
        self.admin = get_user_model().objects.create_superuser(username="root", password=self.password)

    def login(self):
        response = self.client.post(BASE + "login/", {"username": "buyer", "password": self.password}, format="json")
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])
        return response.data

    def test_register_and_reject_privilege_fields(self):
        data = {"username": "newbuyer", "email": "new@example.com", "password": self.password}
        self.assertEqual(self.client.post(BASE + "register/", {**data, "is_superuser": True}, format="json").status_code, 400)
        response = self.client.post(BASE + "register/", data, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["roles"], ["Customer"])
        self.assertNotIn("password", response.data)

    def test_weak_password(self):
        response = self.client.post(BASE + "register/", {"username": "newbuyer", "email": "new@example.com", "password": "123"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_profile_and_role_protection(self):
        self.assertEqual(self.client.get(BASE + "me/").status_code, 401)
        self.login()
        self.assertEqual(self.client.get(BASE + "me/").data["username"], "buyer")
        response = self.client.patch(BASE + "me/", {"first_name": "Sam", "is_superuser": True}, format="json")
        self.assertEqual(response.status_code, 200)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_superuser)
        self.assertEqual(self.customer.first_name, "Sam")
        self.assertEqual(self.client.get(BASE + "users/").status_code, 403)
        self.assertEqual(self.client.post(BASE + f"users/{self.customer.pk}/roles/", {"role": "Food Truck Owner"}, format="json").status_code, 403)

    def test_admin_role_management(self):
        self.client.force_authenticate(self.admin)
        url = BASE + f"users/{self.customer.pk}/roles/"
        self.assertEqual(self.client.get(BASE + "users/").status_code, 200)
        response = self.client.post(url, {"role": "Food Truck Owner"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Food Truck Owner", response.data["roles"])
        self.assertEqual(self.client.post(url, {"role": "Admin"}, format="json").status_code, 400)
        self.assertNotIn("Food Truck Owner", self.client.delete(url, {"role": "Food Truck Owner"}, format="json").data["roles"])

    def test_rotation_and_logout(self):
        tokens = self.login()
        refreshed = self.client.post(BASE + "token/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(refreshed.status_code, 200)
        self.assertEqual(self.client.post(BASE + "token/refresh/", {"refresh": tokens["refresh"]}, format="json").status_code, 401)
        self.assertEqual(self.client.post(BASE + "logout/", {"refresh": refreshed.data["refresh"]}, format="json").status_code, 204)
        self.assertEqual(self.client.post(BASE + "token/refresh/", {"refresh": refreshed.data["refresh"]}, format="json").status_code, 401)
