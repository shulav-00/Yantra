from io import StringIO
from unittest.mock import patch
from django.core.management import call_command, CommandError
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from apps.foodtrucks.services import create_truck
from .models import PaymentAccount


class SandboxPreflightTests(TestCase):
    def setUp(self):
        admin = get_user_model().objects.create_superuser(username="root", password="test-password")
        self.truck = create_truck(actor=admin, name="Sandbox")
        PaymentAccount.objects.create(food_truck=self.truck, provider_account_id="acct_test")

    @override_settings(STRIPE_SECRET_KEY="sk_live_fake")
    @patch("stripe.Account.retrieve")
    def test_refuses_live_keys(self, retrieve):
        with self.assertRaises(CommandError):
            call_command("check_stripe_sandbox", truck_id=self.truck.pk)
        retrieve.assert_not_called()

    @override_settings(STRIPE_SECRET_KEY="sk_test_fake", STRIPE_WEBHOOK_SECRET="whsec_platform",
                       STRIPE_CONNECT_WEBHOOK_SECRET="whsec_connect")
    @patch("stripe.Account.retrieve")
    def test_ready_account(self, retrieve):
        retrieve.side_effect = [{"id": "acct_platform"}, {"id": "acct_test", "country": "AU",
                                "charges_enabled": True, "payouts_enabled": True}]
        out = StringIO()
        call_command("check_stripe_sandbox", truck_id=self.truck.pk, stdout=out)
        self.assertIn("checks passed", out.getvalue())
        self.assertEqual(retrieve.call_count, 2)

    @override_settings(STRIPE_SECRET_KEY="sk_test_fake", STRIPE_WEBHOOK_SECRET="whsec_same",
                       STRIPE_CONNECT_WEBHOOK_SECRET="whsec_same")
    @patch("stripe.Account.retrieve")
    def test_refuses_shared_secrets(self, retrieve):
        with self.assertRaises(CommandError):
            call_command("check_stripe_sandbox", truck_id=self.truck.pk)
        retrieve.assert_not_called()
