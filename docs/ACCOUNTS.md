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

The matrix describes intended domain behaviour; only the role gates and assignment service currently exist.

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

No public registration or login endpoint is implemented. No automatic default role is assigned to arbitrary ORM-created users; use the registration service. Admin provisioning is separate (createsuperuser). Groups do not yet have domain model permissions because those models do not exist. Domain endpoints must combine role checks, object ownership and subscription rules as appropriate. User-supplied role, is_staff and is_superuser fields must never be accepted by public registration.
