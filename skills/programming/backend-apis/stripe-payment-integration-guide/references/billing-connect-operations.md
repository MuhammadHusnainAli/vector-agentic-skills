# Billing, Connect and Operations

## Subscriptions

- Model plans as Products with Prices (recurring interval, currency); never hard-code amounts.
- Create via Checkout (`mode: "subscription"`) or the Subscriptions API with `payment_behavior: "default_incomplete"` and
  confirm the first invoice's PaymentIntent on the client.
- Entitlements follow webhooks: grant on `invoice.paid` / `customer.subscription.updated` (status `active`/`trialing`),
  restrict on `past_due`/`unpaid`/`canceled` per policy.
- Upgrades/downgrades: proration behaviour chosen explicitly (`create_prorations`, `always_invoice`, `none`).
- Dunning: Smart Retries, emails for failed payments, customer portal for updating cards and cancelling.
- Trials: `trial_period_days` or `trial_end`; `customer.subscription.trial_will_end` reminders.

## Refunds and disputes

- Refunds via API with idempotency keys and a reason; partial refunds tracked against order lines.
- Disputes: stop further fulfilment for the customer if policy says so, collect evidence (receipts, delivery proof, logs),
  submit before the deadline, track outcome; monitor dispute rate (card network thresholds around 1% are risky).

## Connect

| Model | Who owns the customer relationship | Use |
|-------|-------------------------------------|-----|
| Standard accounts | Connected account | Platforms where sellers have full Stripe dashboards |
| Express accounts | Shared; Stripe-hosted onboarding | Marketplaces with light onboarding |
| Custom accounts | Platform | Full white-label; you handle more compliance |

Charge types: destination charges (platform charges, transfers to seller with `application_fee_amount`), separate charges
and transfers (multi-seller orders), direct charges (seller's account). Handle `account.updated` for verification status
and payouts enabled.

## Testing

- Test mode keys; test cards for success, declines, 3DS required (`4000 0027 6000 3184`), insufficient funds.
- Test clocks for subscriptions (advance time through trials, renewals, failures).
- `stripe listen` / `stripe trigger` for webhooks locally.
- End-to-end tests against test mode on every release for core payment paths.

## API versions

Pin `apiVersion` in the SDK client and the webhook endpoint version; read the changelog and test the upgrade in a branch
with test mode before switching; webhook endpoints can be created with a specific version to migrate gradually.

## Reconciliation

- Daily job: list balance transactions / payouts and match to internal orders, refunds and fees; flag mismatches
  (paid in Stripe, not fulfilled; fulfilled, not paid).
- Store Stripe object IDs and amounts on internal records; never rely only on webhooks for financial truth.
- Reporting: Stripe Sigma or data exports to the warehouse.
