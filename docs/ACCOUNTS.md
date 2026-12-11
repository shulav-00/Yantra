# Accounts and access control

## Implemented foundation

Custom User extends AbstractUser. Customer and Food Truck Owner are Django Groups; memberships are many-to-many. Admin is represented by an active Django superuser, not an ordinary group, so a group alone cannot grant platform administration.

| Capability | Admin | Food Truck Owner | Customer |
| --- | --- | --- | --- |
| Platform administration | Yes | No | No |
| Assign/revoke ordinary roles | Yes | No | No |
| Manage food trucks and menus | All | Authorised resources only (planned) | No |
| Browse and order | Yes | With customer role | Yes |
| Purchase subscriptions | Yes | Planned | Planned |

The matrix describes intended domain behaviour; role gates, assignment services and account endpoints currently exist.

## Setup

From backend, install dependencies, configure .env, then run:
    
    python manage.py makemigrations accounts
    python manage.py migrate
    python manage.py setup_roles
    python manage.py createsuperuser

Admin login is available at /admin/. Only active superusers can administer users and groups via Django admin.

## Service interface

- register_customer(username=..., password=..., email=...): creates a customer with hashed password. Internal service; callers must validate inputs and password policy before calling.
- assign_role(actor=..., user=..., role=Role.FOOD_TRUCK_OWNER): superuser-only.
- revoke_role(...): superuser-only.
- has_role(user, role): inactive and anonymous users denied; active superusers pass all role checks.
- IsPlatformAdmin, IsCustomer, IsFoodTruckOwner: reusable DRF permission gates.

No automatic default role is assigned to arbitrary ORM-created users; use the registration service. Admin provisioning is separate (createsuperuser). Groups do not yet have domain model permissions because those models do not exist. Domain endpoints must combine role checks, object ownership and subscription rules as appropriate. User-supplied role, is_staff and is_superuser fields must never be accepted by public registration.


## REST API (v1)

Base: /api/v1/accounts/

| Method | Path | Access |
| --- | --- | --- |
| POST | register/ | Public; username, email, password |
| POST | login/ | Public; username, password; returns access and refresh |
| POST | token/refresh/ | Refresh token; returns rotated token pair |
| POST | logout/ | Bearer access token and own refresh token |
| GET/PATCH | me/ | Authenticated; only first_name and last_name writable |
| GET | users/ | Admin; paginated |
| GET | users/{id}/ | Admin |
| POST/DELETE | users/{id}/roles/ | Admin; body {"role":"Food Truck Owner"} or {"role":"Customer"} |

Registration always creates Customer membership. Username is the login identifier inherited from AbstractUser; email is required but not unique or verified yet. Admin accounts are provisioned separately. Owner privileges are granted by admin only.

Send Authorization: Bearer <access> on protected requests. Access tokens last five minutes; refresh tokens seven days, rotated and blacklisted on refresh. Logout blacklists the submitted refresh token, not an already issued access token. Store tokens securely on the mobile device; use HTTPS in deployment. Role permissions are checked against the database, not trusted from token claims.

Registration and token endpoints have basic scoped throttles; production needs shared cache, proxy configuration and stronger abuse controls. Password reset, email verification, MFA, account recovery and owner approval workflows remain future work. Run migrate for the token blacklist tables and accounts schema. No payment/cart APIs are implemented here.
