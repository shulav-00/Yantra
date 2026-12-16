# Development progress

## Phase 1: foundation
- Seven Django apps scaffolded and registered.
- Custom user model, DRF, settings, environment example, PostgreSQL configuration and SQLite fallback.
- Health endpoint, setup instructions and secret ignore rules.

## Phase 2: accounts RBAC foundation
- Multiple ordinary roles through Django Groups; admin through active superuser.
- Role setup command, customer creation service, privileged role assignment and revocation.
- Reusable API permission classes and superuser-only user/group admin.
- Test cases for role setup, assignment, denial, registration and permission checks.

## Verification status
Source committed to develop. Runtime tests and database migrations must be run in a configured Python environment. No claim of passing tests until execution is recorded.

## Next
Generate and commit initial accounts migration; validate runtime and tests; validate the account API; then food truck ownership and menu models.

## Phase 3: accounts REST API
- Registration with password validation and customer-only role assignment.
- JWT login, rotating refresh tokens and logout blacklist.
- Own profile and administrator-only user listing, details and ordinary role management.
- API regression tests written; execution pending.

## Phase 4: food truck domain
- Models and membership services, public and management REST endpoints, access control and API tests written.
- Runtime validation and migrations pending. Next: verify accounts and food trucks, then menu.

## Phase 5: menu domain
- Menu, category, item, modifier group and option models, nested public catalogue, scoped management APIs and tests written.
- Migrations and runtime tests pending across accounts, foodtrucks and menu. Next: verify these modules, then cart.

## Phase 6: cart domain
- Registered and guest carts, hashed expiring guest credentials, per-truck cart constraints, item and modifier selection validation, live server-side pricing, guest merge, REST endpoints and tests written.
- Migrations and runtime tests remain pending. Next: verify implemented domains and design subscriptions.

## Phase 7: subscription domain
- Admin-created plans, customer/truck enrollment, operating-hour metering integrated into food truck state transitions, per-session accrued charges and API tests written.
- Payment collection, periodic billing, automatic closing safeguards and runtime verification pending. Next: orders and payments.

## Phase 8: orders domain
- Checkout, guest tracking credentials, immutable snapshots, fulfilment state machine, manual/automatic acceptance, cancellation, expiry command, durable events and API tests written.
- Migrations and runtime verification pending. Next: payments including verified confirmation, cancellation/refund event consumption and Stripe Connect onboarding.

## Phase 9: payments
- Sandbox Stripe adapter, direct order payments, manual usage invoice generation and settlement, signed webhook processing, cancellation/refund worker and tests written.
- Seven core REST domains have source implementations. Migrations, runtime tests, sandbox verification, automated billing, onboarding and production hardening pending. Next: backend verification before realtime.

## Phase 10: backend verification initiated
- Added SQLite/PostgreSQL CI workflow with temporary migration generation and migration artifact, checks and full test execution.
- Static fixes for concurrent menu patch, test cache isolation and connected account uniqueness handling.
- Local installation blocked by unavailable Django distribution. CI result, committed migrations and runtime verification pending; see VERIFICATION.md.

## Phase 10 — first CI findings
- Run 49589499733: both database jobs passed installation, syntax, Django checks, migration generation/application and role setup. Each ran 47 tests with 12 errors (35 passed); all reported errors stemmed from the cart view passing food_truck_id to a service expecting truck_id.
- Fixed the argument mapping without changing the public API. Existing cart/order tests serve as regression coverage; fresh CI results pending.

## Phase 10 — verified baseline
- CI run 49590538699 passed 47/47 tests on both SQLite and PostgreSQL. Initial migrations retrieved from its artifact 16905331281 (archive SHA256 verified, Python syntax checked) and committed.
- CI now rejects uncommitted model changes instead of generating migrations automatically. Fresh verification of committed migrations pending.

## Phase 11: API contract
- CI run 49592810807 passed with committed migrations on SQLite and PostgreSQL.
- Added OpenAPI generation, Swagger/ReDoc (development only by default), custom action contracts, guest authentication schemes, schema test and CI validation/artifact. New CI results pending.

## Phase 12: cross-application testing
- Run 49595266871 passed 48 tests per database and OpenAPI validation (0 errors, 4 warnings).
- Added five cross-domain API workflows with genuine JWT and locally signed Stripe events, mocked network calls, and cancellation/refund worker coverage. Fresh CI pending; see INTEGRATION_TESTING.md.

## Phase 13: concurrency and security
- Run 49596556514 passed 53/53 on each database. Added seven PostgreSQL concurrent transaction regressions and hardening for cart locks, subscription quota bypass and payment endpoint throttling. New CI pending; see SECURITY.md.

## Phase 14: Stripe sandbox preparation
- Added read-only account/config preflight, three mocked preflight regressions and a manual sandbox acceptance runbook. Actual Stripe verification blocked pending user-controlled sandbox credentials and connected test account. Concurrency CI run 49597503077 was still running at initial check.

## Phase 15: realtime
- Run 49598794074 passed 63 PostgreSQL tests and 56 SQLite tests (7 intentional skips). Added Channels/Daphne, Redis, authenticated read-only order/truck streams, outbox dispatch worker and five tests. Fresh CI pending; see REALTIME.md. Stripe external sandbox still deferred.

## Phase 16: integrated realtime verification
- First realtime CI run 49600696407 blocked before tests by Redis health-command quoting. Fixed configuration and added three integration regressions. Fresh CI pending.

## Phase 17: backend baseline candidate
- CI 49601596709 passed 71 PostgreSQL tests and 64 SQLite tests (7 skipped), including all eight realtime tests.
- Resolved schema component/operation naming collisions in source, configured explicit status enum names, added a regression and made schema warnings fatal. Candidate 0.1.0-rc.1 documented; new CI pending. Actual Stripe and production gates outstanding.

## Phase 18: web-first integration
- Release candidate CI 49602870167 failed on nested enum override import paths. Replaced with explicit choice pairs.
- Added same-origin web PWA with real REST customer and business workflows, Stripe.js sandbox payment initiation and REST polling. Browser WebSocket auth, complete management UI and browser acceptance testing remain pending. CI pending.

## Phase 19: browser realtime
- CI 49607463010 passed 75 PostgreSQL tests and 68 SQLite tests (7 skipped), including strict OpenAPI and frontend syntax checks.
- Added scoped one-use browser tickets, WebSocket reconnect and REST fallback, selected kitchen live updates and three Redis-backed browser handshake regressions. Fresh CI pending.

## Phase 20: persistent browser authentication
- CI 49763088826 passed 78 PostgreSQL tests and 71 SQLite tests (7 skipped).
- Added same-origin CSRF-protected browser login/refresh/logout, path-scoped HttpOnly rotating refresh cookie, in-memory access token restoration and four regression tests. CI pending. Native JWT contract unchanged.

## Phase 21: owner management
- CI 49765526365 passed 82 PostgreSQL tests and 75 SQLite tests (7 skipped).
- Added nested catalogue editor, owner settings, public ordering links, dynamic PWA icon configuration. Original binary logo upload and browser acceptance remain pending.

## Phase 22: owner onboarding usability fix
- Added administrator-only ownership assignment in Django admin and PWA, explicit role/empty-truck guidance, and three regressions for assignment, menu access, invalid membership changes and staff permission boundaries. Existing ownership security retained; CI pending.

## Phase 23: modular React admin foundation
- Added React/TypeScript/Vite feature architecture, same-origin platform routing, admin overview, users and ownership, trucks, subscriptions, payments and independent frontend build CI. Legacy owner and customer screens preserved. Build and browser verification pending. Further feature migration awaits user direction.
