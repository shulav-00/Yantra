"""Read-only checks; never creates or confirms a payment."""
import stripe
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from apps.payments.models import PaymentAccount


class Command(BaseCommand):
    help = "Verify local Stripe sandbox configuration and connected account readiness."

    def add_arguments(self, parser):
        parser.add_argument("--truck-id", type=int, required=True)

    def handle(self, *args, **options):
        key = settings.STRIPE_SECRET_KEY
        if not key.startswith("sk_test_"):
            raise CommandError("A Stripe test secret key is required; live keys are prohibited.")
        secrets = (settings.STRIPE_WEBHOOK_SECRET, settings.STRIPE_CONNECT_WEBHOOK_SECRET)
        if not all(s.startswith("whsec_") for s in secrets):
            raise CommandError("Configure both webhook signing secrets.")
        if secrets[0] == secrets[1]:
            raise CommandError("Use separate signing secrets for platform and Connect listeners.")
        account = PaymentAccount.objects.filter(food_truck_id=options["truck_id"]).first()
        if not account:
            raise CommandError("Assign a connected test account to this truck first.")
        try:
            platform = stripe.Account.retrieve(api_key=key)
            remote = stripe.Account.retrieve(account.provider_account_id, api_key=key)
        except stripe.StripeError:
            raise CommandError("Stripe account retrieval failed; check sandbox credentials and account access.") from None
        if platform["id"] == remote["id"] or remote["id"] != account.provider_account_id:
            raise CommandError("Connected account must differ from platform and match the assigned account.")
        if remote.get("country") != "AU" or not remote.get("charges_enabled") or not remote.get("payouts_enabled"):
            raise CommandError("Connected Australian test account is not ready for charges and payouts.")
        self.stdout.write(self.style.SUCCESS("Sandbox configuration and connected account checks passed."))
        self.stdout.write("No payment created. Webhook delivery and settlement still require end-to-end testing.")
