# Cross-application verification

Baseline CI run 49595266871: 48/48 tests on SQLite and PostgreSQL, OpenAPI generation with 0 errors and 4 warnings.

Five new HTTP workflow tests in backend/config/test_workflows.py cover:
- Registered account registration, JWT login, owner role assignment, plan enrolment, menu setup, open truck, public catalogue, cart, checkout, direct charge, signed webhook, duplicate event, amount/signature rejection, ownership isolation and collection.
- Guest checkout with separate order token after cart session expiry, connected-account payment, owner rejection and idempotent full refund processing.
- Six hours at AUD 1.50, closed-session billing, admin invoice generation, duplicate prevention, owner access and separate platform payment.
- Unpaid order expiry followed by late payment and refund.
- Unpaid cancellation followed by provider intent cancellation without refund.

Only Stripe network calls are mocked; webhook HMAC signatures are generated locally and verified by the actual SDK. No real Stripe account or funds are used. Clock is controlled for usage metering and expiry is simulated in the database. Tests use real HTTP routing, serializers, JWT, services, database and management commands.

Run from backend: python manage.py test config.test_workflows --verbosity 2. CI runs the entire suite on both databases. New test outcomes are pending. These sequential tests do not establish concurrency safety or actual Stripe sandbox acceptance. Next: examine CI, resolve schema warnings, test concurrent checkout/webhooks, and configure genuine Stripe test accounts and signing secrets outside Git before realtime development.
