# Payment Flows

## Checkout Session (hosted)

```ts
// server
const session = await stripe.checkout.sessions.create({
  mode: "payment",
  line_items: cart.items.map((i) => ({ price: i.stripePriceId, quantity: i.quantity })),   // server-side cart
  customer: customer.stripeId,
  client_reference_id: order.id,
  metadata: { orderId: order.id },
  success_url: `${BASE}/orders/${order.id}?session_id={CHECKOUT_SESSION_ID}`,
  cancel_url: `${BASE}/cart`,
}, { idempotencyKey: `checkout:${order.id}:${order.version}` });
return redirect(session.url);
```
Fulfil on `checkout.session.completed` (and `checkout.session.async_payment_succeeded` for delayed methods such as bank
debits); the success page only shows status by reading your order.

## PaymentIntent + Payment Element (custom UI)

```ts
// server
const pi = await stripe.paymentIntents.create({
  amount: computeTotal(order),            // server-side, minor units
  currency: order.currency,
  customer: customer.stripeId,
  automatic_payment_methods: { enabled: true },
  metadata: { orderId: order.id },
}, { idempotencyKey: `pi:${order.id}` });
return { clientSecret: pi.client_secret };

// client
const { error } = await stripe.confirmPayment({ elements, confirmParams: { return_url: `${BASE}/orders/${orderId}` } });
if (error) showError(error.message);      // card declined, validation; 3DS handled inside confirmPayment
```

## PaymentIntent statuses

| Status | Meaning | Action |
|--------|---------|--------|
| requires_payment_method | New or failed | Collect/retry payment method |
| requires_confirmation | Created, not confirmed | Confirm |
| requires_action | 3DS or other customer action | Client handles (`handleNextAction`); off-session: email the customer to authenticate |
| processing | Async methods | Wait for webhook |
| requires_capture | Authorised (manual capture) | Capture within the authorisation window |
| succeeded | Paid | Fulfil (via webhook) |
| canceled | Cancelled | Release order |

## Saved cards and off-session

- SetupIntent (or `setup_future_usage: "off_session"`) saves a PaymentMethod with SCA authentication up front.
- Off-session charge: `confirm: true, off_session: true`; on `authentication_required` decline, notify the customer to
  complete payment on-session.

## Webhook events (typical)

| Event | Handle |
|-------|--------|
| `checkout.session.completed` / `async_payment_succeeded` / `async_payment_failed` | Fulfil or fail the order |
| `payment_intent.succeeded` / `payment_intent.payment_failed` | Fulfil / notify |
| `charge.refunded` / `refund.updated` | Update refund state |
| `charge.dispute.created` / `closed` | Freeze fulfilment, gather evidence, record outcome |
| `invoice.paid` / `invoice.payment_failed` | Subscription access and dunning |
| `customer.subscription.updated` / `deleted` | Entitlements |

Handlers re-fetch the object (`stripe.paymentIntents.retrieve`) when ordering matters, and are idempotent by object ID
and status (an order already paid stays paid).

## Idempotency keys

Derive from your own IDs (`pi:{orderId}`, `refund:{refundRequestId}`) so retries reuse the key; Stripe keeps keys for at
least 24 hours and returns the original result. A key reused with different parameters returns an error.
