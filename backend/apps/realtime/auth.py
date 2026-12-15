from types import SimpleNamespace
from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import APIException
from apps.orders.permissions import customer_order
from apps.foodtrucks.services import managed_trucks


@database_sync_to_async
def authorized(scope, kind, pk):
    headers = {}
    for key, value in scope.get("headers", []):
        if key.lower() in (b"authorization", b"x-order-token"):
            if key.lower() in headers or len(value) > 4096:
                return False
            headers[key.lower()] = value
    user = AnonymousUser()
    try:
        if b"authorization" in headers:
            auth = JWTAuthentication()
            raw = auth.get_raw_token(headers[b"authorization"])
            if raw is None:
                return False
            user = auth.get_user(auth.get_validated_token(raw))
        if kind == "truck":
            return user.is_authenticated and managed_trucks(user).filter(pk=pk).exists()
        request = SimpleNamespace(user=user, headers={
            "X-Order-Token": headers.get(b"x-order-token", b"").decode("ascii")})
        customer_order(request, pk)
        return True
    except (APIException, UnicodeError, ValueError):
        return False
