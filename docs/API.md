# Yantra REST API contract

OpenAPI generation uses drf-spectacular; interactive Swagger UI and ReDoc use bundled static assets (no CDN dependency). Documentation routes default to DEBUG and can be enabled explicitly with API_DOCS_ENABLED=True in a trusted environment. They are not intended for public production exposure. API role/ownership checks are unchanged.

Local development: install requirements, migrate, setup_roles, runserver.
- http://127.0.0.1:8000/api/docs/ — Swagger UI
- http://127.0.0.1:8000/api/redoc/ — ReDoc
- http://127.0.0.1:8000/api/schema/ — machine-readable OpenAPI

JWT: obtain access/refresh via accounts/login/; use access token as Bearer in Swagger Authorize. Cart guest credentials from cart/guest/ use X-Guest-Token; checkout returns a separate guest_order_token for order tracking and payment using X-Order-Token. Do not log credentials or payment client secrets. Signed Stripe webhook routes require Stripe-Signature; Swagger cannot create valid provider signatures on its own.

Generate offline: python manage.py spectacular --file schema.yaml --validate.
CI validates generated schema and uploads it for mobile integration. Schema contract tests check core paths and guest auth. Explicit request/response annotations cover custom actions; role-specific restrictions and error cases are described in domain docs and still require further schema refinement. Validation warnings are not yet fatal. Do not assume every error variant or business rule is represented.

Previous baseline CI run 49592810807 passed both databases with committed migrations. New schema integration needs fresh CI verification. Stripe remains sandbox-only.

Baseline candidate: schema warnings are now fatal in CI. OrderItem/OrderOption components are distinct from menu components; cart_clear_items and cart_remove_item have stable distinct operation IDs. See BACKEND_BASELINE.md. Candidate verification pending.
