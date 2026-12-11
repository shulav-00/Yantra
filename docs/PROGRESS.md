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
Generate and commit initial accounts migration; validate runtime and tests; implement validated registration and mobile authentication endpoints; then food truck ownership and menu models.
