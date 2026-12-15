# Orders

Pickup-only checkout for registered customers and guests. Each cart produces at most one order (database one-to-one constraint). Checkout locks identity, cart and truck in that order, revalidates catalogue/availability with the same truck lock used by menu writers, compares the client-confirmed expected total to the server total, snapshots names, prices, modifiers, quantities and pickup location, and marks cart converted atomically. Repeating checkout with the same cart and total returns the existing order. Converted carts are immutable through cart APIs. A cancelled/expired order requires a new cart; cart restoration is deferred.

Guest checkout returns a per-order access token (HMAC derived from server secret, order UUID and guest credential; only its hash is stored). It remains valid after guest session expiry. Send X-Order-Token on detail/cancel requests; keep it in secure storage, never log it. Retries can reissue the same token while the original guest session is valid and the signing secret is unchanged. Account orders require JWT. Tokens are bearer credentials, not collection identifiers; revocation/recovery and retention policy remain future work. Collection identifier is a globally unique UUID, not a short PIN; a shorter human-friendly display number can be designed later.

## Lifecycle
pending_payment -> confirmed -> accepted -> preparing -> ready -> completed.
Pending orders may cancel or expire; confirmed, accepted and preparing may cancel. Customer cancellation is immediate before acceptance; after acceptance/preparation it creates an approval request. Owner may reject with a reason. Ready/completed refunds require support workflow. Status history and durable outbox events are written in the same transaction. Payment/refund state belongs to payments, not orders.

Manual acceptance is default. Truck owners can set auto_accept_orders via existing truck PATCH. Verified payment auto-accepts only when truck remains open and active. Otherwise paid order stays confirmed for manual resolution. Closing a truck does not cancel outstanding orders.

The internal confirm_verified_payment(order_id, amount, currency) service is NOT an HTTP route. Future payments module must verify provider signature, account, unique transaction, amount/currency, and capture status before calling it. Late payments on expired/cancelled orders must be reconciled/refunded by payments. Zero-total orders need an explicit trusted settlement path in payments. No live charges or refunds are implemented. Cancellation and expiry emit payment-cancellation/refund requests; no worker consumes them yet. Outbox delivery, retries, deduplication and event ordering are future work.

Unpaid orders expire after 15 minutes; run python manage.py expire_orders periodically (scheduler not installed). The confirmation service rejects late payments even before command runs. Admin and owner APIs are scoped; owner dashboard excludes pending and expired orders, but includes cancelled records. Admin can view all orders. No hard deletion.

## REST API
Base /api/v1/orders/

| Method | Path | Access |
| --- | --- | --- |
| POST | checkout/ | Customer JWT or X-Guest-Token |
| GET | / | Registered customer's history |
| GET | {uuid}/ | Own order JWT or X-Order-Token |
| POST | {uuid}/cancel/ | Same |
| GET | manage/trucks/{id}/ | Truck member/admin |
| GET | manage/{uuid}/ | Truck member/admin |
| POST | manage/{uuid}/{action}/ | Truck member/admin |
| GET | admin/ | Admin |

Checkout body {"cart_id":1,"expected_total":"26.00"}. A changed total returns 400 and current_total. Owner actions: accept (optional preparation_minutes 1–240), prepare, ready, complete, reject (reason required). Customer cancellation accepts optional reason. Owner list supports ?status=confirmed etc. All amounts are AUD, no separate tax/discount/fee calculation yet. Food revenue is intended to go directly to the truck via Stripe Connect, with zero Yantra commission initially; provider integration pending.

## Verification
Tests written for checkout/idempotency, snapshots, guest access after expiry, owner isolation, transitions, auto-accept, cancellation/refund event, expiry and unavailable items. Migrations/runtime testing pending. PostgreSQL concurrency and payment integration require verification before production.
