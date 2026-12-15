# Backend verification gate

All seven REST domains have initial source implementations; this is not a production certification. Local dependency installation was attempted in the chat execution environment and failed because no matching Django distribution was available. No local runtime tests or migrations were executed.

The Backend verification GitHub Actions workflow checks both SQLite and PostgreSQL 16 with Python 3.12. It installs dependencies, compiles source, runs Django checks, generates temporary initial migrations, applies them to a disposable database, seeds roles and runs all Django tests. It uploads the SQLite migration files for review. Once generated migrations are committed, remove the temporary generation step and retain makemigrations --check --dry-run as a strict CI gate.

Review workflow results at https://github.com/shulav-00/Yantra/actions. Do not treat a pending or absent run as a pass.

## Local reproducible procedure
From backend with a configured virtual environment and .env:
    python -m pip install -r requirements.txt
    python manage.py check
    python manage.py makemigrations accounts foodtrucks menu cart subscriptions orders payments
    python manage.py migrate
    python manage.py setup_roles
    python manage.py test --verbosity 2

Review generated migrations before committing. Use a disposable database; never point tests or migration experiments at production.

## Remaining release gates
- Commit and review migrations; run full suite on both databases.
- Add concurrency regressions for checkout, catalogue writes, operating usage and webhook/refund races.
- Verify end-to-end guest and authenticated purchase workflows and Stripe Connect sandbox onboarding, payment, webhook and refund.
- Add OpenAPI schema and validate API contracts, including custom actions.
- Resolve automatic invoicing/collection, customer digital subscription billing, reconciliation, overnight closing and operational safeguards.
- Review authentication recovery, account deletion/retention, rate limits, secret handling, audit and deployment settings.
- Only then add realtime and test integrated backend before mobile development.

Static fixes in this phase: refresh menu model after acquiring the truck lock and revalidate selection limits; isolate cache in cart/order tests; return a validation error for conflicting connected account assignment. Runtime coverage still pending.

## First CI result
Run 49589499733: 35/47 tests passed on each database; 12 errors shared the cart argument mismatch. The view now explicitly maps food_truck_id to truck_id. Generated migrations were uploaded as artifact 16903002060; not yet reviewed or committed. Re-run CI to verify the fix and uncover any previously masked failures.

## Second CI result and migration baseline
Run 49590538699 passed all 47 tests on each database. The exact seven generated migration files from artifact 16905331281 are now versioned. CI no longer generates migrations automatically; makemigrations --check --dry-run is a strict gate. A fresh run must verify the committed baseline. Earlier sections describe historical setup.
