---
name: stripe-payment-integration-guide
description: "Integrate Stripe payments correctly: choosing Checkout, Payment Element or Payment Links, PaymentIntents and SetupIntents lifecycles, server-side amount calculation, confirming on the client with Stripe.js, handling requires_action and 3D Secure/SCA, idempotency keys on every POST, webhooks as the source of truth for fulfilment (payment_intent.succeeded, checkout.session.completed, invoice.paid), subscriptions and Billing (prices, trials, proration, dunning, customer portal), refunds and disputes, saved payment methods and off-session charges, Connect for marketplaces, test mode and test clocks, API version pinning, and reconciliation. Reviews integrations for prices sent from the browser, fulfilment on the client redirect instead of webhooks, missing idempotency keys, unverified webhooks, unhandled requires_action, card data touching your servers and no reconciliation. Use when adding one-time payments, subscriptions or marketplace payouts with Stripe."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Stripe Payment Integration Guide

Stripe makes taking a payment easy. Making the integration correct means following a few non-negotiable rules. The server
decides the amount. Every POST carries an idempotency key. Fulfilment happens on a verified webhook, not on the browser
redirect, because users close tabs. 3D Secure (`requires_action`) is a normal path, not an error. Card data never touches
your servers. This skill picks the right Stripe product for the use case and builds the flow around those rules.

## Trigger Conditions

Activate this skill when the user:
- Adds one-time payments, subscriptions, invoices or saved cards with Stripe
- Builds a marketplace or platform with Stripe Connect
- Has payments marked paid that weren't, double charges, missing fulfilment or failed 3DS flows
- Reviews a Stripe integration before launch

Webhook endpoint mechanics: [webhook-receiver-builder](../webhook-receiver-builder/SKILL.md). Signature details: [webhook-signature-verifier-writer](../webhook-signature-verifier-writer/SKILL.md).
Checkout UX: [ecommerce-checkout-ui-designer](../../../design/ui-design/ecommerce-checkout-ui-designer/SKILL.md). Idempotency: [idempotency-key-designer](../idempotency-key-designer/SKILL.md).

## Choosing the Integration

| Need | Use |
|------|-----|
| Fastest, hosted, many payment methods | Stripe Checkout (hosted or embedded) |
| Custom payment form in your UI | Payment Element + PaymentIntents |
| Save a card for later / off-session charges | SetupIntents (+ `setup_future_usage` on PaymentIntents) |
| Subscriptions | Billing: Products/Prices + Checkout (mode=subscription) or Subscriptions API + customer portal |
| No-code links | Payment Links |
| Marketplace / platform payouts | Connect (Express or Custom accounts), destination charges or separate charges and transfers |

## Workflow

```
1. PRODUCT   -> choose from the table; define Products/Prices in Stripe (not hard-coded amounts in the client)
2. CREATE    -> server creates Checkout Session or PaymentIntent from server-side cart; Idempotency-Key on every POST
3. CONFIRM   -> Stripe.js confirms in the browser; handles 3DS automatically; return_url page shows "processing"
4. FULFIL    -> webhook (verified) marks the order paid and fulfils; idempotent by event/object ID (references/payment-flows.md)
5. RECOVER   -> failed payments, requires_action off-session, dunning for subscriptions
6. REFUND    -> refunds and disputes handled via API + webhooks; evidence submission process
7. OPERATE   -> pinned API version, test mode + test clocks, reconciliation with balance transactions (references/billing-connect-operations.md)
```

## Rules

| Rule | Why |
|------|-----|
| Amount and currency computed on the server | Browser-provided prices are trivially tampered with |
| Idempotency-Key on every create/confirm POST | Network retries otherwise double-charge |
| Fulfil on webhooks; the redirect page only displays status | Users close the tab; redirects can be forged |
| Verify webhook signatures on the raw body | Anyone can POST to your endpoint |
| Store Stripe IDs (customer, payment_intent, subscription) on your records | Reconciliation and support |
| Use Stripe.js / Elements / Checkout for card entry | Keeps card data off your servers (PCI SAQ A) |
| Pin the API version; upgrade deliberately | Behaviour changes between versions |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SP001 | high | Amount or price ID accepted from the client without server-side validation |
| SP002 | high | Fulfilment on client redirect or on PaymentIntent creation instead of webhooks |
| SP003 | high | POSTs without idempotency keys |
| SP004 | high | Webhooks not signature-verified |
| SP005 | high | Raw card numbers sent to your servers |
| SP006 | medium | `requires_action` / 3DS not handled (on-session and off-session) |
| SP007 | medium | Webhook handler not idempotent or not handling out-of-order events |
| SP008 | medium | No reconciliation between Stripe and internal records |
| SP009 | low | Unpinned API version; test clocks not used for subscription tests |

## Output

Integration choice, server endpoints and client code for the stack, webhook handlers per event, data model for Stripe IDs,
subscription and refund flows, test plan with test cards and clocks, reconciliation job, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [payment-flows.md](references/payment-flows.md) | Checkout and PaymentIntent flows with code, 3DS, saved cards, off-session, webhook events to handle, idempotency |
| [billing-connect-operations.md](references/billing-connect-operations.md) | Subscriptions and dunning, refunds and disputes, Connect models, testing, API versions, reconciliation |
