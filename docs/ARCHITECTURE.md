# Yantra architecture

## Confirmed direction

Modular monolith: one Django backend with separate domain apps, Django REST Framework for the API, React Native for mobile. PostgreSQL is the intended database; SQLite is a local fallback.

| App | Responsibility |
| --- | --- |
| accounts | Identity, multiple roles, permissions |
| foodtrucks | Businesses and ownership |
| menu | Menus, categories and food items |
| cart | Registered and guest carts |
| subscriptions | Plans, assignments and feature entitlements for customers and food trucks |
| payments | Shared payment infrastructure for purchases and subscriptions |
| orders | Order records and fulfilment |

## Relationships and workflows (partially implemented)

- Users may hold multiple roles; administrators have platform-wide access.
- Users with appropriate permissions may create multiple menus. Menus belong to food trucks and record their creator (implemented; runtime verification pending).
- Food trucks may have multiple owners, and owners may manage multiple trucks (membership models and API implemented; runtime verification pending).
- Guest and registered users share a cart model with hashed guest tokens, explicit cart merging and one active cart per identity per truck (implemented; runtime verification pending).
- Food checkout creates a locked-price pending order from a validated cart; verified payment confirmation is an internal service, provider integration pending.
- Proposed subscription checkout: plan selection -> pending subscription -> payment verification -> active entitlements.
- Role permissions and subscription entitlements are distinct. Domain apps must enforce ownership as well as role permissions.
- Prices are calculated server-side; payment verification is server-side; financial records must remain auditable.

## Open decisions

Menu item reuse (deferred; initial items are category-specific), periodic subscription settlement and feature rules, payment provider, revenue/payout model, mobile authentication and detailed endpoints remain to be finalised.

## Development sequence
Complete and test each REST domain, then implement a separate realtime app using Django Channels and Redis, test the integrated backend, then develop React Native. See FOODTRUCKS.md for the food truck API.

Menu hierarchy and API: see [MENU.md](MENU.md).

Cart identity, pricing and API: see [CART.md](CART.md).

Subscriptions: admin-created plans; truck subscriptions measure operating hours from open to close, with rate snapshots and per-session billing records. Customer subscriptions belong to users. See [SUBSCRIPTIONS.md](SUBSCRIPTIONS.md).

Orders: pickup lifecycle, immutable price snapshots, status history and transactional outbox. Stripe Connect direct charges with no initial platform commission are the intended food payment flow; hourly subscription revenue is separate. See [ORDERS.md](ORDERS.md).

Payments: Stripe Connect direct charges with no application fee for food orders, separate platform-account usage invoice payments, signed webhooks and refund event worker (sandbox only; runtime verification pending). See [PAYMENTS.md](PAYMENTS.md).
