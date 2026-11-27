# Use Case Specification

## Fully dressed template (Cockburn)

```markdown
## UC2 Renew subscription
Scope: Subscription Portal   Level: user goal   Primary actor: Customer
Stakeholders and interests:
- Customer: keeps access without interruption; charged the correct price
- Finance: payment captured, invoice issued, revenue recognised correctly
- Support: clear status when renewals fail
Preconditions: customer is signed in; has a subscription expiring within 30 days or expired < 14 days ago
Minimal guarantee: no charge without an active renewed subscription; every attempt logged
Success guarantee: subscription extended by one period; payment captured; invoice emailed
Trigger: customer chooses to renew (or renewal reminder link)

Main success scenario:
1. Customer selects renewal of the subscription.
2. System shows the plan, period and current price including tax.
3. Customer confirms using the saved payment method.
4. System requests payment from the payment provider.
5. Payment provider confirms the payment.
6. System extends the subscription, issues the invoice and confirms to the customer.

Extensions:
2a. Plan is discontinued: System offers the replacement plan; customer accepts (continue at 3) or leaves.
3a. Customer wants a different payment method: Customer adds a card (UC7 Add payment method); continue at 4.
4a. Payment provider does not respond within 10 s: System checks payment status by idempotency key; if unknown, shows
    "We're confirming your payment" and completes asynchronously; never charges twice.
5a. Payment declined: System shows the reason category and offers another method; subscription unchanged.
6a. Invoice service unavailable: System extends the subscription and queues invoice generation.

Technology and data variations: 3. Payment by card, PayPal or SEPA direct debit.
Frequency: ~20k per month, peaks at month end.
Open issues: proration for mid-period plan changes?
```

## Casual form

Title, primary actor, a paragraph for the main scenario, bullet list of key extensions. Enough for most agile teams.

## Deriving stories and tests

- Main success scenario -> first story ("Renew with saved card").
- Each extension or variation -> further stories ("Renewal when the plan is discontinued", "Pay renewal with SEPA").
- Each path (main + each extension) -> at least one test case; preconditions and guarantees become assertions.

## Sources

Alistair Cockburn, *Writing Effective Use Cases* (2000); Ivar Jacobson et al., "Use-Case 2.0" (2011); OMG UML 2.5
specification (use case diagrams).
