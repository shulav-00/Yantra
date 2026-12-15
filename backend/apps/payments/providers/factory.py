from .stripe_provider import StripeProvider


def get_provider():
    return StripeProvider()
