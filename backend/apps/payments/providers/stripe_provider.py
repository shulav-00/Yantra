import stripe
from django.conf import settings
from rest_framework.exceptions import APIException, ValidationError


class ProviderUnavailable(APIException):
    status_code = 503
    default_detail = "Payment provider unavailable."


def minor_units(amount):
    return int(amount * 100)


class StripeProvider:
    def __init__(self):
        # Test-only implementation: never allow a live API key in this release.
        if not settings.STRIPE_SECRET_KEY.startswith("sk_test_"):
            raise ProviderUnavailable("Configure a Stripe test secret key.")
        self.key = settings.STRIPE_SECRET_KEY

    def options(self, payment):
        opts = {"api_key": self.key}
        if payment.account_id:
            opts["stripe_account"] = payment.account_id
        return opts

    def create_intent(self, payment):
        return stripe.PaymentIntent.create(
            amount=minor_units(payment.amount), currency=payment.currency.lower(),
            payment_method_types=["card"], metadata={"yantra_payment": str(payment.pk)},
            idempotency_key=f"yantra-intent-{payment.pk}", **self.options(payment))

    def retrieve_intent(self, payment, intent_id):
        return stripe.PaymentIntent.retrieve(intent_id, **self.options(payment))

    def cancel_intent(self, payment, intent_id):
        return stripe.PaymentIntent.cancel(intent_id,
            idempotency_key=f"yantra-cancel-{payment.pk}", **self.options(payment))

    def refund(self, payment, intent_id):
        return stripe.Refund.create(payment_intent=intent_id, amount=minor_units(payment.amount),
            idempotency_key=f"yantra-refund-{payment.pk}", **self.options(payment))

    def retrieve_refund(self, payment, refund_id):
        return stripe.Refund.retrieve(refund_id, **self.options(payment))

    def retrieve_account(self, account_id):
        return stripe.Account.retrieve(account_id, api_key=self.key)

    def verify_event(self, body, signature, *, connect):
        secret = settings.STRIPE_CONNECT_WEBHOOK_SECRET if connect else settings.STRIPE_WEBHOOK_SECRET
        if not secret:
            raise ProviderUnavailable("Webhook signing secret missing.")
        try:
            event = stripe.Webhook.construct_event(body, signature, secret)
        except (ValueError, stripe.SignatureVerificationError) as exc:
            raise ValidationError("Invalid webhook signature or payload.") from exc
        if event.get("livemode") or bool(event.get("account")) != connect:
            raise ValidationError("Unexpected webhook account or mode.")
        return event
