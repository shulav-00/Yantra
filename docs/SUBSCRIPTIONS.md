# Subscriptions and operating-hour billing

Administrators create and edit their own plans using the REST API. Plan fields include audience, billing model, rate, active status, feature metadata and optional menu/item limits. There are no hardcoded paid rates. Truck plans are hourly postpaid or free; customer plans are free or monthly. Paid monthly customer subscriptions remain pending until future verified payment integration. No money is collected by this module.

## Operating usage

1. Create a closed truck and choose an active plan (owner or admin).
2. Opening an active truck requires an active subscription and creates exactly one usage session.
3. Time continues while the truck is open, even if the owner disconnects or receives no orders.
4. Closing or deactivating the truck ends the session and creates exactly one billing record atomically.
5. The charge is the agreed hourly rate times elapsed whole seconds / 3600, rounded half-up to AUD cents per session. Example: six hours at $1.50/h = $9.00. Free plans record zero cost.
6. Existing subscriptions retain their agreed rate; changing plan rates affects new subscriptions only. Plan audience and billing model are immutable. Deactivating a plan prevents new signups, not existing service. Quotas are live plan settings and count all catalogue records, including inactive ones.

One current subscription per truck or customer account. Admins can assign plans to a truck or customer; owners can choose plans for their own trucks. Cancel only when truck is closed; old usage and billing records remain. Customer accounts may browse/order without a paid plan. Metadata features are descriptive until domain-specific enforcement is added.

Row locks on the truck serialize state changes on PostgreSQL. Billing records are charges accrued per operating session, not invoices or payment receipts. No periodic invoicing, free-hour credits, automatic billing, payment collection, refunds, auto-close, cap, renewal, or payment verification yet. No scheduled guard currently closes trucks left open overnight; manual closure is essential. Existing open trucks from earlier versions must be reconciled/closed before activating billing, as no historical usage is backfilled.

## REST API
Base /api/v1/subscriptions/

| Method | Path | Access |
| --- | --- | --- |
| GET | plans/ | Public active plans |
| GET/POST | admin/plans/ | Admin |
| GET/PATCH | admin/plans/{id}/ | Admin |
| GET/POST | / | Authenticated; own account or managed trucks, admin all |
| GET | {id}/ | Subscriber or admin |
| POST | {id}/cancel/ | Subscriber or admin |
| GET | {id}/usage/ | Subscriber or admin |
| GET | {id}/billing/ | Subscriber or admin |

Admin plan example: {"name":"Pay as you go","audience":"truck","billing_model":"hourly","rate":"1.50","max_menus":5,"max_menu_items":100,"features":{"analytics":true}}.
Subscribe example: {"plan_id":1,"food_truck_id":2}. For own customer subscription omit food_truck_id; admin may supply user_id.
Open/close via PATCH /api/v1/foodtrucks/manage/{id}/ with {"is_open":true} or false. Protected routes require JWT. Django admin is read-only for subscription records; use admin REST endpoints for creation/updates.

## Testing
Tests written for plan control, no-plan open denial, idempotent open/close, six-hour charge, snapshot rate, ownership, cancellation, pending monthly subscriptions and menu quota. Cart fixtures updated to use free subscription plans. Runtime execution and migrations pending.
