# Yantra backend

Python 3.10+ required. From backend/:

    python -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env
    python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

Replace SECRET_KEY in .env with the generated value. On Windows use .venv\Scripts\Activate.ps1 and Copy-Item instead of cp.
SQLite is the local fallback; set DATABASE_URL to an existing PostgreSQL database to use PostgreSQL.

    python manage.py check
    python manage.py makemigrations --check --dry-run
    python manage.py migrate
    python manage.py setup_roles
    python manage.py test
    python manage.py createsuperuser
    python manage.py runserver

Health endpoint: /api/v1/health/
Admin: /admin/

Apps: accounts (identity and roles), foodtrucks (ownership), menu (catalogue), cart (registered and guest carts), subscriptions (plans and entitlements), payments (shared transactions), orders (fulfilment).
Custom user and RBAC foundations are implemented. Account registration, JWT and role management endpoints are implemented. Food truck, menu, cart, subscription and order models and REST APIs are also implemented; sandbox payment integration is also implemented; verification and production hardening are pending. See ../docs/ACCOUNTS.md. Do not deploy these development settings as-is.

Run python manage.py expire_orders periodically to expire unpaid orders; production scheduling is pending.

Payment sandbox setup: see ../docs/PAYMENTS.md. Run process_payment_events with a single worker; scheduling pending.

CI and verification procedure: see ../docs/VERIFICATION.md.

API docs (DEBUG or API_DOCS_ENABLED=True): /api/docs/, /api/redoc/, /api/schema/. Generate with python manage.py spectacular --file schema.yaml --validate. See ../docs/API.md.
