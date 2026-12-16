"""Same-origin browser refresh cookie; native JWT endpoints remain unchanged."""
from django.conf import settings
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST
from django.http import JsonResponse
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken, TokenError
from rest_framework.exceptions import APIException
import json
from functools import wraps
from django.core.cache import cache
from django.utils.crypto import salted_hmac


def limited(scope, maximum):
    def decorate(view):
        @wraps(view)
        def wrapped(request):
            # Approximate per-IP limit; trust REMOTE_ADDR only, not forwarded headers.
            key = 'browser-auth:' + scope + ':' + salted_hmac('browser-auth', request.META.get('REMOTE_ADDR', '')).hexdigest()
            cache.add(key, 0, timeout=60)
            try:
                count = cache.incr(key)
            except ValueError:
                cache.add(key, 1, timeout=60)
                count = 1
            if count > maximum:
                return response({'detail': 'Too many requests. Try again shortly.'}, 429)
            return view(request)
        return wrapped
    return decorate

COOKIE = "yantra_refresh"
PATH = "/browser-auth/"


def response(data, status=200):
    r = JsonResponse(data, status=status)
    r["Cache-Control"] = "no-store"
    return r


def set_refresh(r, token):
    r.set_cookie(COOKIE, token, max_age=604800, httponly=True,
                 secure=settings.BROWSER_COOKIE_SECURE, samesite="Strict", path=PATH)
    return r


@require_GET
def csrf(request):
    return response({"csrfToken": get_token(request)})


@require_POST
@csrf_protect
@limited('login', 20)
def login(request):
    try:
        data = json.loads(request.body)
        serializer = TokenObtainPairSerializer(data=data, context={"request": request})
        serializer.is_valid(raise_exception=True)
    except (ValueError, APIException, TokenError):
        return response({"detail": "Invalid login credentials."}, 401)
    # Retire the prior browser refresh credential when switching accounts.
    previous = request.COOKIES.get(COOKIE)
    if previous:
        try:
            RefreshToken(previous).blacklist()
        except TokenError:
            pass
    return set_refresh(response({"access": serializer.validated_data["access"]}),
                       serializer.validated_data["refresh"])


@require_POST
@csrf_protect
@limited('refresh', 60)
def refresh(request):
    try:
        serializer = TokenRefreshSerializer(data={"refresh": request.COOKIES.get(COOKIE, "")})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
    except (APIException, TokenError):
        return response({"detail": "Session expired. Sign in again."}, 401)
    return set_refresh(response({"access": data["access"]}), data["refresh"])


@require_POST
@csrf_protect
def logout(request):
    token = request.COOKIES.get(COOKIE)
    if token:
        try:
            RefreshToken(token).blacklist()
        except TokenError:
            pass
    r = response({"signed_out": True})
    r.delete_cookie(COOKIE, path=PATH, samesite="Strict")
    return r
