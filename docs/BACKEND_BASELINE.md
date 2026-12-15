# Backend development baseline (0.1.0-rc.1 candidate)

This is a candidate for mobile integration, not a production release. The verified parent c9da0aa passed CI run 49601596709: PostgreSQL 71/71; SQLite 64 passed, seven intentional PostgreSQL-only skips; Redis-backed realtime tests passed. Four OpenAPI warnings were present. This candidate fixes component and operation naming and makes schema warnings fatal; its own CI must pass before acceptance. Main remains untouched.

## Architecture
Eight Django applications: accounts (JWT and roles), foodtrucks (ownership), menu (catalogue), cart (guest/customer), subscriptions (hourly usage), orders (immutable snapshots and fulfilment), payments (sandbox Stripe direct charges and platform invoices), realtime (Channels/Redis outbox). PostgreSQL is authoritative. REST mutates state, WebSocket messages invalidate cached REST state. See API.md, REALTIME.md and the generated CI schema artifact.

## Mobile contract
- REST prefix /api/v1/; JWT access token 5 minutes, rotating refresh token 7 days. Secure storage and serialized refresh; never retry non-idempotent writes blindly.
- Guest cart header X-Guest-Token; checkout returns a separate X-Order-Token credential. Store securely; never put credentials in URL or logs.
- Use server-calculated AUD decimal strings; confirm expected_total before checkout. Repeated checkout on the same cart is idempotent.
- Payment initiation returns client_secret and connected_account. SDK must use correct connected account context. Only server-verified provider settlement confirms orders.
- WebSocket routes /ws/v1/orders/{uuid}/ and /ws/v1/trucks/{id}/orders/. Use appropriate auth headers and allowed Origin. On subscribed, refresh REST; on order.event refresh relevant REST state; deduplicate by event_id. Reconnect with exponential backoff/jitter, refresh JWT as needed. Periodic REST refresh is advisable because Redis delivery is best effort.
- Owner dashboard uses REST for acceptance and fulfilment. Guest/customer access and truck ownership enforced server-side.

## Before public release
- Genuine Stripe sandbox account setup, SDK payment flow, webhook and refund verification; live payments currently prohibited.
- Self-service onboarding, saved payment consent and automated billing, customer paid subscriptions, reconciliation and tax invoices.
- Production PostgreSQL/Redis/ASGI deployment, HTTPS/WSS, secret rotation, worker supervision, backups/restore, monitoring, connection limits, distributed throttling and load/security testing.
- Account recovery/deletion and privacy retention; guest token recovery; push notifications if required.
- Mobile integration and device testing, app store compliance.

## Acceptance gate
CI on both databases, strict OpenAPI generation, and Redis realtime integration must pass for this candidate. Record the exact accepted commit and CI run before using it as a stable mobile contract. Do not merge main or enable live payments as part of this candidate.
