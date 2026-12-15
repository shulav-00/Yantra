# Cart domain

## Models and identity
GuestSession holds a SHA-256 hash of a cryptographically random bearer token, expiry and revocation timestamps. Cart belongs to exactly one user or guest session and one food truck. Conditional unique constraints allow one active cart per identity per truck. CartItem references a menu item, quantity and instructions; CartItemOption references selected modifier options.

Guests obtain a token once and send X-Guest-Token over HTTPS; store it securely on device, never in URLs or logs. Token lifetime is seven days (fixed). Registered customers use JWT. When both headers are sent, authenticated identity wins; guest transfer requires explicit merge. Admin oversight is read-only and separate from ordinary customer carts.

## API
Base /api/v1/cart/

| Method | Path | Purpose |
| --- | --- | --- |
| POST | guest/ | Public, create guest token |
| GET | / | List own active carts |
| POST | / | Get/create active cart, body {"food_truck_id":1} |
| GET | {id}/ | Own cart and live quote |
| POST | {id}/items/ | Add line |
| DELETE | {id}/items/ | Clear cart |
| PATCH | {id}/items/{line_id}/ | Update quantity, options or instructions |
| DELETE | {id}/items/{line_id}/ | Remove line |
| POST | merge/ | Authenticated customer, body {"guest_token":"..."} |
| GET | admin/ | Admin-only oversight |

Add body: {"menu_item_id":1,"quantity":2,"option_ids":[3],"special_instructions":"No onion"}. Each add creates a separate line; no automatic consolidation. Up to 99 units per line, 100 lines per cart, 50 distinct options per line. Prices are never accepted from clients. Quote uses current decimal AUD prices, including selected modifiers multiplied by quantity; excludes future discounts, taxes or other fees not already included in catalogue prices. Invalid or unavailable selections remain visible with validation errors; checkout_eligible is false. This flag is indicative only, not a guarantee.

One truck per cart; multiple simultaneous carts across trucks. Creating or adding requires active/open truck and active available catalogue. Required modifier groups, max/min selection counts, duplicates and cross-item options validated. Cross-user/cart access returns 404. Guest merge transfers active lines into account carts transactionally, rejects invalid guest selections or line overflow, marks source merged and revokes the guest token. Existing account lines are not silently removed.

PostgreSQL row locks serialise mutations per identity/cart; SQLite is a development fallback, not a concurrency guarantee. Expired guest tokens are denied; periodic cleanup/status transitions, order conversion and final catalogue locking/snapshots remain future work. No order/payment is created by this module. Checkout must revalidate identity, current catalogue, subscription benefits and final totals in the orders workflow.

## Verification
API tests written for identity, guest merge, expiry, pricing, modifiers, ownership, quantity, availability and cross-truck restrictions. Migrations and runtime tests pending.

Order conversion is now implemented in orders/checkout; see ORDERS.md. A converted cart cannot be edited. Payment processing remains pending.
