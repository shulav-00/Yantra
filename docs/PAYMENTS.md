# Payments (sandbox implementation)

Food purchases use Stripe Connect direct PaymentIntents on the truck's connected account. No application fee or transfer to Yantra is set. Stripe's connected-account configuration determines fees, liability and payout schedules. Hourly usage charges are invoiced separately and paid on the platform account. All amounts AUD. No raw card data or client secrets stored. The Stripe adapter explicitly refuses live keys. No real charges have been made.

## Setup
Install requirements, configure STRIPE_SECRET_KEY (sk_test_), STRIPE_WEBHOOK_SECRET for platform events and STRIPE_CONNECT_WEBHOOK_SECRET for connected-account events. Register both endpoints with Stripe; subscribe to payment_intent.succeeded. Admin manually assigns a verified Australian connected account created via Stripe's dashboard/onboarding; account association must be checked against the actual business out of band. Self-service onboarding/account links and liability configuration are not implemented. Connected account readiness is retrieved before initiating payment.

## API
Base /api/v1/payments/
- POST orders/{uuid}/: own order JWT or X-Order-Token; returns payment_id, client_secret, connected_account. Mobile Stripe SDK must use that account context. GET returns payment/refund status.
- POST admin/trucks/{id}/account/: admin, body {"account_id":"acct_..."}.
- POST admin/trucks/{id}/invoice/: admin, aggregates all positive uninvoiced AUD closed-session charges, no duplicates. This is an internal statement, not a GST tax invoice.
- GET invoices/: scoped truck owners/admin.
- POST invoices/{uuid}/: scoped owner/admin, payment intent on Yantra platform account. GET returns payment status.
- POST webhooks/stripe/ and webhooks/stripe-connect/: signed provider events only, separate secrets.

One payment and reusable PaymentIntent per order/invoice. Retries reuse the provider idempotency key; stale unresolved attempts require manual review. Success validates account, intent, metadata, currency, amount received and status, deduplicates event IDs, and confirms order or marks invoice paid. Late successful order payments create full refund requests instead of fulfilment. No public mark-paid route. Failed card attempts may retry the same intent. Zero-price settlement not implemented.

Run expire_orders and process_payment_events periodically with a single worker in sandbox. Worker consumes cancellation/refund requests independently of future realtime consumers, retrieves provider state, cancels pending intents and requests full refunds. Refund status is polled. Unresolved intent creation, older ambiguous refund attempts, failed refunds, disputes and unknown events require manual reconciliation. No partial refunds or automatic dispute handling. No automatic weekly invoicing/collection yet: saved payment methods, consent, off-session recovery, scheduling, GST, credit limits, customer digital subscription billing and reconciliation tooling are pending. No production deployment until concurrency, webhook replay, cancellation races, SDK and Stripe sandbox end-to-end tests pass. Test files written; migrations and runtime tests pending.

See STRIPE_SANDBOX.md for the actual provider acceptance runbook and check_stripe_sandbox command. Actual external verification remains pending.
