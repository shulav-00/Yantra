# Realtime application

Django Channels/Daphne ASGI and Redis channel layer. REST remains authoritative. Version 1 delivers order lifecycle invalidation events only; no websocket mutation, push notifications, menu or subscription events yet.

## Routes
- /ws/v1/orders/{uuid}/ — own order, JWT Authorization: Bearer access token or X-Order-Token for guest.
- /ws/v1/trucks/{id}/orders/ — JWT owner membership or admin.

Native mobile clients must supply headers and an allowed Origin; no URL query credentials. Browser clients need a later ticket-based handshake if custom headers unavailable. Permission checked at handshake, every delivery and every 30 seconds. Access token expiration requires reconnect with fresh token. Close 4403 unauthorized, 4400 unsupported message. Send literal {"type":"ping"} for pong.

After subscribed message, fetch REST state. Each order.event contains event_id, event, order_id and occurred_at; fetch REST again, deduplicate event IDs, never infer latest state from delivery ordering. On reconnect use exponential backoff with jitter and refresh REST after subscription. Mobile reconnection implementation pending. Owner stream excludes unpaid creation and cancellations. No private payloads or credentials broadcast.

## Running locally
Install requirements, migrate, configure Redis and REDIS_URL. Run python manage.py runserver and in a separate process python manage.py dispatch_realtime. Without REDIS_URL in-memory layer is for isolated tests only; dispatcher refuses it.

Outbox polling processes committed rows in creation order, marking published_at after dispatch. Separate payment receipts are unchanged. Redis group send is best effort (can drop under capacity or disconnect); retries may duplicate, no exactly-once guarantee. Run one dispatcher initially. Existing historical events may be drained on startup. Production requires Redis security, TLS/WSS, process supervision, connection limits, monitoring and load testing.

CI adds Redis service and five websocket tests. Actual Stripe verification remains pending.

## Verification follow-up
CI run 49600696407 failed during Redis container creation (single-quoted health command), before tests ran. Changed health-command quoting to match PostgreSQL. Added three regressions for retryable dispatcher failure, access revocation during a connection, payment event delivery and REST recovery after disconnect. Payment event is simulated through the real settlement service, not an external Stripe transaction. Fresh CI pending.

CI run 49601596709 passed all eight realtime tests on both databases. Mobile contract and outstanding release gates: BACKEND_BASELINE.md.

## Browser transport
POST /api/v1/realtime/ticket/ with kind (order or truck), resource_id, and ordinary REST authentication. The response contains a one-use 30-second opaque ticket, stored in Redis and atomically consumed at handshake. Browser offers subprotocols yantra.v1 and ticket.<opaque>; only yantra.v1 is negotiated. No query-string credentials. Scope, role and original token are revalidated; Redis unavailable returns 503. PWA reconnects with backoff, refreshes REST on notifications and every 15 seconds as fallback. The selected kitchen dashboard refreshes independently of menu forms. Redis must be private, access-controlled and protected in transit in production; it briefly holds original authentication credentials. Redact WebSocket subprotocol headers in infrastructure logs. Browser acceptance tests pending.
