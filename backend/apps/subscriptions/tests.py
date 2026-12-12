from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase
from apps.accounts.roles import Role
from apps.accounts.services import assign_role, register_customer
from apps.foodtrucks.services import create_truck
from .models import SubscriptionPlan, Subscription, UsageSession, BillingRecord

BASE = "/api/v1/subscriptions/"


class SubscriptionTests(APITestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username="admin", password="test-password")
        self.owner = register_customer(username="owner", password="test-password")
        self.other = register_customer(username="other", password="test-password")
        for user in (self.owner, self.other):
            assign_role(actor=self.admin, user=user, role=Role.FOOD_TRUCK_OWNER)
        self.truck = create_truck(actor=self.owner, name="Momo", is_active=True)
        self.plan = SubscriptionPlan.objects.create(name="Hourly", audience="truck", billing_model="hourly", rate="1.50")
        self.truck_url = f"/api/v1/foodtrucks/manage/{self.truck.pk}/"

    def enroll(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(BASE, {"plan_id": self.plan.pk, "food_truck_id": self.truck.pk}, format="json")
        self.assertEqual(response.status_code, 201)
        return response.data["id"]

    def test_admin_plan_control(self):
        data = {"name": "My plan", "audience": "truck", "billing_model": "hourly", "rate": "2.00"}
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post(BASE + "admin/plans/", data, format="json").status_code, 403)
        self.client.force_authenticate(self.admin)
        response = self.client.post(BASE + "admin/plans/", data, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client.patch(BASE + f"admin/plans/{response.data['id']}/", {"rate": "-1"}, format="json").status_code, 400)

    def test_open_close_and_rate_snapshot(self):
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.patch(self.truck_url, {"is_open": True}, format="json").status_code, 400)
        sid = self.enroll()
        start = timezone.now()
        with patch("apps.subscriptions.services.timezone.now", return_value=start):
            self.assertEqual(self.client.patch(self.truck_url, {"is_open": True}, format="json").status_code, 200)
            self.assertEqual(self.client.patch(self.truck_url, {"is_open": True}, format="json").status_code, 200)
        self.assertEqual(UsageSession.objects.count(), 1)
        self.plan.rate = Decimal("3.00")
        self.plan.save()
        with patch("apps.subscriptions.services.timezone.now", return_value=start + timedelta(hours=6)):
            self.assertEqual(self.client.patch(self.truck_url, {"is_open": False}, format="json").status_code, 200)
            self.assertEqual(self.client.patch(self.truck_url, {"is_open": False}, format="json").status_code, 200)
        record = BillingRecord.objects.get()
        self.assertEqual(record.billable_seconds, 21600)
        self.assertEqual(record.amount, Decimal("9.00"))
        self.assertEqual(self.client.get(BASE + f"{sid}/billing/").status_code, 200)

    def test_subscription_isolation_and_cancel(self):
        sid = self.enroll()
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(BASE + f"{sid}/").status_code, 404)
        self.assertEqual(self.client.post(BASE, {"plan_id": self.plan.pk, "food_truck_id": self.truck.pk}, format="json").status_code, 404)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.patch(self.truck_url, {"is_open": True}, format="json").status_code, 200)
        self.assertEqual(self.client.post(BASE + f"{sid}/cancel/").status_code, 400)
        self.client.patch(self.truck_url, {"is_open": False}, format="json")
        self.assertEqual(self.client.post(BASE + f"{sid}/cancel/").data["status"], "cancelled")

    def test_customer_monthly_pending(self):
        plan = SubscriptionPlan.objects.create(name="Member", audience="customer", billing_model="monthly", rate="9.99")
        self.client.force_authenticate(self.owner)
        response = self.client.post(BASE, {"plan_id": plan.pk}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], Subscription.Status.PENDING)
        self.assertEqual(self.client.post(BASE, {"plan_id": self.plan.pk}, format="json").status_code, 400)

    def test_menu_limit(self):
        self.plan.max_menus = 1
        self.plan.save()
        self.enroll()
        url = f"/api/v1/menu/manage/trucks/{self.truck.pk}/menus/"
        self.assertEqual(self.client.post(url, {"name": "Lunch"}, format="json").status_code, 201)
        self.assertEqual(self.client.post(url, {"name": "Dinner"}, format="json").status_code, 400)
