# Food trucks

FoodTruck represents a business listing. FoodTruckMembership joins users to trucks (many-to-many); a unique constraint prevents duplicate memberships. created_by is audit provenance, not the ownership gate.

An active owner-role user may create trucks and receives a membership automatically. Only platform administrators can add or remove other memberships in this version. A truck must retain at least one membership. Revoking a user's owner role prevents management even if the membership remains; administrators must maintain active ownership. Administrators can manage all trucks through the API.

Listings default to inactive and closed. Active listings are publicly readable by guests and customers. An inactive listing cannot be open through the API. Owners may update their own listings; no hard delete endpoint is provided. Django admin listings are read-only to avoid bypassing domain services.

## API
Base /api/v1/foodtrucks/

| Method | Path | Access |
| --- | --- | --- |
| GET | / | Public, active only, paginated |
| GET | /{id}/ | Public, active only |
| GET | /manage/ | Owner's memberships or admin all, paginated |
| POST | /manage/ | Owner or admin |
| GET/PATCH | /manage/{id}/ | Member with owner role or admin |
| GET | /manage/{id}/owners/ | Admin |
| POST/DELETE | /manage/{id}/owners/ | Admin, body {"user_id": 123} |

Create example: {"name":"Momo Truck","description":"Nepali street food","location":"Perth","is_active":true,"is_open":true}

Protected requests use Authorization: Bearer <access>. Cross-truck requests return 404; unauthorised roles receive 403. Membership changes return 204.

Decisions: text location only, no GPS, operating schedules, approval workflow, subscription enforcement or payments yet. Public listing activation is owner-controlled in this initial version. Menus will reference FoodTruck; use managed_trucks/can_manage to scope future endpoints.

## Verification
API tests written for public visibility, creation, role gates, cross-truck access, shared ownership and last-owner protection. Migrations and runtime tests pending. Run makemigrations accounts foodtrucks, migrate, setup_roles and test in a configured environment.

Order acceptance: owners may PATCH auto_accept_orders (default false). Trucks must be created closed and subscribe before opening; see SUBSCRIPTIONS.md and ORDERS.md for updated rules.
