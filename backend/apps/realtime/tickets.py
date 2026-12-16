"""One-use browser handshake credentials, shared through Redis.

Only the hash is used as a Redis key. The original JWT or guest credential is
kept server-side for at most 30 seconds, then revalidated by the existing
consumer throughout the connection. Redis GETDEL is atomic across workers.
"""
import hashlib
import json
import secrets
from django.conf import settings
from redis import Redis
from redis.exceptions import RedisError
from rest_framework.exceptions import APIException

TTL = 30
PREFIX = "yantra:ws-ticket:"


class TicketUnavailable(APIException):
    status_code = 503
    default_detail = "Realtime temporarily unavailable."


def key(token):
    return PREFIX + hashlib.sha256(token.encode("ascii")).hexdigest()


def issue(kind, pk, headers):
    if not settings.REDIS_URL:
        raise TicketUnavailable()
    token = secrets.token_urlsafe(32)
    try:
        with Redis.from_url(settings.REDIS_URL, socket_timeout=2, socket_connect_timeout=2) as client:
            created = client.set(key(token), json.dumps({"kind": kind, "pk": str(pk), "headers": headers}),
                                 ex=TTL, nx=True)
    except RedisError:
        raise TicketUnavailable() from None
    if not created:
        raise TicketUnavailable()
    return token


def consume(token, kind, pk):
    if not settings.REDIS_URL or len(token) != 43 or not token.isascii() or not all(
        c.isalnum() or c in "-_" for c in token
    ):
        return None
    try:
        with Redis.from_url(settings.REDIS_URL, socket_timeout=2, socket_connect_timeout=2) as client:
            raw = client.getdel(key(token))
        if raw is None:
            return None
        value = json.loads(raw)
        if value["kind"] != kind or value["pk"] != str(pk):
            return None
        return [(k.encode("ascii"), v.encode("ascii")) for k, v in value["headers"]]
    except (RedisError, ValueError, KeyError, TypeError, UnicodeError):
        return None
