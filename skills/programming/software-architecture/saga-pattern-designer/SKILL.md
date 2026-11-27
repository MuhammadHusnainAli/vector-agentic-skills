---
name: saga-pattern-designer
description: "Design sagas that keep data consistent across services without distributed transactions: deciding that a saga is needed (vs merging boundaries), orchestration vs choreography, step design with compensating transactions, pivot and retriable steps, semantic locks and other countermeasures for the missing isolation (lost updates, dirty reads, fuzzy reads), timeouts and deadlines, idempotent steps and compensations, persisting saga state, failure scenarios and recovery, observability per saga instance, and implementations with Temporal, AWS Step Functions, Camunda/Zeebe, MassTransit, Axon or a hand-rolled state machine with the outbox. Includes a saga design table template and failure matrix. Reviews designs for compensations that can fail silently, non-idempotent steps, missing timeouts, pivot steps placed early, intermediate states visible to users without semantic locks and choreography chains nobody can trace. Use when designing multi-service business transactions."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Saga Pattern Designer

When an order spans Inventory, Payments and Shipping, each with its own database, there's no transaction to roll back.
A saga replaces it with a sequence of local transactions, each with a compensating action that semantically undoes it.
The hard parts are the ones textbooks skip. Compensations can fail too. Steps get retried and must be idempotent. Other
requests see intermediate states (the missing "I" in ACID). And some steps can't be undone, so they must come last. This
skill designs the sequence, the countermeasures and the failure handling, then maps it onto an orchestration engine or
events.

## Trigger Conditions

Activate this skill when the user:
- Needs a business transaction across services or databases
- Chooses orchestration vs choreography for a multi-step process
- Has inconsistent data after partial failures, or compensations that don't work

Event infrastructure: [event-driven-architecture-designer](../event-driven-architecture-designer/SKILL.md), [outbox-pattern-implementer](../../backend-apis/outbox-pattern-implementer/SKILL.md), [idempotency-key-designer](../../backend-apis/idempotency-key-designer/SKILL.md).
Workflow engines: [step-functions-workflow-designer](../../backend-apis/step-functions-workflow-designer/SKILL.md). Consensus/2PC background: [distributed-consensus-pattern-explainer](../distributed-consensus-pattern-explainer/SKILL.md).

## Step Types (Richardson)

| Type | Meaning | Placement |
|------|---------|-----------|
| Compensatable | Can be undone by a compensating transaction | Before the pivot |
| Pivot | Go/no-go point; after it the saga must complete | Exactly one; as late as possible |
| Retriable | Guaranteed to succeed eventually (retry until done) | After the pivot |

## Workflow

```
1. NEED      -> confirm atomicity is needed across owners (or merge boundaries) (references/saga-design.md)
2. STEPS     -> table: step, service, action, compensation, type (compensatable/pivot/retriable)
3. ORDER     -> compensatable first, pivot (e.g. capture payment) late, retriable after
4. ISOLATION -> countermeasures: semantic locks (PENDING states), commutative updates, re-read values, versioning
5. FAILURES  -> matrix: each step failing, compensation failing, timeouts, duplicates
6. STYLE     -> orchestration (engine/state machine) or choreography (events) (references/saga-implementations.md)
7. OPERATE   -> saga state visible per instance; alerts on stuck sagas; manual resolution runbook
```

## Example: Place Order

| # | Step | Service | Compensation | Type |
|---|------|---------|--------------|------|
| 1 | Create order (PENDING) | Orders | Mark order REJECTED | Compensatable |
| 2 | Reserve stock | Inventory | Release reservation | Compensatable |
| 3 | Authorise payment | Payments | Void authorisation | Compensatable |
| 4 | Capture payment | Payments | (refund is a business process, not a compensation) | Pivot |
| 5 | Create shipment | Shipping | none, retried until success | Retriable |
| 6 | Mark order CONFIRMED | Orders | none | Retriable |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SG001 | high | Compensations not retried/idempotent; failures leave half-done sagas silently |
| SG002 | high | Steps not idempotent under redelivery |
| SG003 | high | Irreversible step (email sent, payment captured) before compensatable steps |
| SG004 | medium | No timeouts/deadlines; sagas wait forever |
| SG005 | medium | Intermediate states visible without semantic locks (PENDING) |
| SG006 | medium | Long choreography without a place to see saga state |

## Output

Step table with compensations and types, isolation countermeasures, failure matrix, orchestration/choreography choice
with implementation skeleton, and operational runbook.

## Additional Resources

| File | Content |
|------|---------|
| [saga-design.md](references/saga-design.md) | When not to use sagas, isolation anomalies and countermeasures, failure matrix, timeouts, state model, sources |
| [saga-implementations.md](references/saga-implementations.md) | Orchestration with Temporal and Step Functions, choreography with events, hand-rolled state machine, monitoring |
