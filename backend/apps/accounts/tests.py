from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.request import Request
from .roles import Role
from .services import assign_role, revoke_role, register_customer, has_role
from .permissions import IsPlatformAdmin, IsFoodTruckOwner, IsCustomer


class FoundationTests(TestCase):
    def test_health(self):
        self.assertEqual(self.client.get("/api/v1/health/").json(), {"status": "ok"})


class RoleTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="admin", password="test-password"
        )
        self.customer = register_customer(username="customer", password="test-password")

    def test_registration(self):
        self.assertTrue(self.customer.check_password("test-password"))
        self.assertTrue(has_role(self.customer, Role.CUSTOMER))
        self.assertFalse(has_role(self.customer, Role.ADMIN))
        self.assertFalse(has_role(self.customer, Role.FOOD_TRUCK_OWNER))

    def test_multiple_roles(self):
        assign_role(actor=self.admin, user=self.customer, role=Role.FOOD_TRUCK_OWNER)
        self.assertTrue(has_role(self.customer, Role.CUSTOMER))
        self.assertTrue(has_role(self.customer, Role.FOOD_TRUCK_OWNER))
        revoke_role(actor=self.admin, user=self.customer, role=Role.FOOD_TRUCK_OWNER)
        self.assertFalse(has_role(self.customer, Role.FOOD_TRUCK_OWNER))

    def test_no_self_promotion(self):
        with self.assertRaises(PermissionDenied):
            assign_role(actor=self.customer, user=self.customer, role=Role.FOOD_TRUCK_OWNER)
        with self.assertRaises(PermissionDenied):
            assign_role(actor=self.admin, user=self.customer, role=Role.ADMIN)

    def test_admin_and_inactive_users(self):
        for role in Role:
            self.assertTrue(has_role(self.admin, role))
        self.admin.is_active = False
        self.assertFalse(has_role(self.admin, Role.ADMIN))
        self.assertFalse(has_role(AnonymousUser(), Role.CUSTOMER))

    def test_role_setup_is_repeatable(self):
        call_command("setup_roles")
        call_command("setup_roles")
        self.assertEqual(Group.objects.filter(name=Role.CUSTOMER.value).count(), 1)
        self.assertEqual(Group.objects.filter(name=Role.FOOD_TRUCK_OWNER.value).count(), 1)

    def test_api_role_gates(self):
        request = Request(APIRequestFactory().get("/"))
        request.user = self.customer
        self.assertTrue(IsCustomer().has_permission(request, None))
        self.assertFalse(IsFoodTruckOwner().has_permission(request, None))
        self.assertFalse(IsPlatformAdmin().has_permission(request, None))
        request.user = self.admin
        self.assertTrue(IsPlatformAdmin().has_permission(request, None))
        self.assertTrue(IsFoodTruckOwner().has_permission(request, None))
