# Concurrency and security engineering

Baseline run 49596556514 passed 53 tests on each database (mock Stripe calls, real local webhook signature verification).

Seven new PostgreSQL-only TransactionTestCase regressions exercise independent connections, a start barrier and bounded statement/lock timeouts: duplicate checkout, duplicate webhook ID, distinct webhook IDs for one intent, payment/cancellation race, duplicate acceptance, duplicate close, close/checkout race. SQLite skips these intentionally; its locking model cannot establish PostgreSQL row-lock semantics. These are targeted races, not a load test.

Changes: cart creation/add/update acquire truck lock before availability validation; subscription enrolment/opening validates existing catalogue against quotas; payment order/invoice endpoints use scoped DRF throttles. Existing subscriptions exceeding newly lowered limits cannot reopen until quota issue resolved; an already-open truck is not forcibly closed. Cart quote remains indicative and checkout revalidates. DRF cache throttling is approximate and not a distributed security boundary.

Production gates remain: actual Stripe sandbox transactions, robust reconciliation and failed refund tooling, distributed worker leases, distributed rate limiting, recovery and deletion policy, deployment HTTPS/secret management, audit and penetration testing, capacity/load tests. No live payments enabled. CI results for this commit pending.
