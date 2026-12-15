# Stripe sandbox verification runbook

Status: prepared, not executed against Stripe. Use a disposable local database and a dedicated Stripe sandbox. Never commit secret keys, webhook secrets or payment client secrets. No production keys or real cards.

## Setup
1. Create a Stripe sandbox with Connect enabled and an Australian test connected account. Complete test onboarding until charges and payouts are enabled. Verify account ownership before linking.
2. Install dependencies, migrate, setup_roles, create an admin, and run Django locally. Use Swagger to register a customer and owner, assign owner role, create truck, hourly plan, subscription and menu. Open truck.
3. Set STRIPE_SECRET_KEY in backend/.env to the sandbox secret (sk_test_). Install and authenticate Stripe CLI to the same sandbox.
4. In separate terminals forward platform and connected events:
   stripe listen --events payment_intent.succeeded --forward-to http://127.0.0.1:8000/api/v1/payments/webhooks/stripe/
   stripe listen --events payment_intent.succeeded --forward-connect-to http://127.0.0.1:8000/api/v1/payments/webhooks/stripe-connect/
   Set each listener's signing secret in its corresponding .env variable; restart Django. Verify the CLI forwards only the intended account scope and use distinct signing secrets. If using dashboard webhook endpoints instead, use their own secrets.
5. As admin POST /api/v1/payments/admin/trucks/{id}/account/ with account_id of the connected test account.
6. Run python manage.py check_stripe_sandbox --truck-id ID. This only reads account information; it does not prove webhook delivery.

## Acceptance checks
- Registered and guest purchase: cart, checkout, initiate order payment with JWT or X-Order-Token. Retrieve the matching PaymentAttempt provider_intent_id from local Django admin. Confirm the existing intent in test mode using Stripe SDK or CLI and pm_card_visa, in the connected-account context. Do not create an unrelated payment via stripe trigger. Observe signed webhook delivery and order confirmed, payment succeeded. Verify connected account owns the charge, no Yantra application fee, correct AUD amount. Complete order.
- Declined payment: use Stripe documented test decline payment method on a fresh pending order. Verify no fulfilment; retry on same intent if supported.
- Rejection/refund: reject a separately paid order, run python manage.py process_payment_events twice and check one refund in the connected account and local database.
- Expired/unpaid cancellation: run expire_orders and process_payment_events; confirm provider intent cancellation. For late success verify refund without fulfilment.
- Hourly billing: close the truck after accruing a payable charge (use a disposable fixture with a six-hour session if necessary), generate invoice as admin, initiate as owner and confirm the existing platform PaymentIntent using sandbox test method without connected account header. Verify invoice paid and platform ownership.
- Replay: resend a genuine event through Stripe where supported, verify no duplicate history or refund.

For each scenario record date, commit, local order/payment/invoice ID, provider object IDs, observed status and pass/fail. Do not record credentials, raw webhook payloads or client secrets. Test-mode payout records are not evidence of actual bank settlement.

## References
https://docs.stripe.com/connect/direct-charges
https://docs.stripe.com/connect/webhooks
https://docs.stripe.com/testing
https://docs.stripe.com/stripe-cli

Remaining: actual sandbox execution, self-service onboarding, payment SDK mobile flow, disputes, off-session billing and production readiness. No live transactions are authorised.
