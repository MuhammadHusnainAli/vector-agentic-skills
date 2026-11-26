# Saga Design

## Before designing a saga

- Do these steps belong to one aggregate/service? If the same team owns the data and it must change atomically, merge.
- Can the business accept a reconciliation process instead (nightly matching, manual review)?
- Is a reservation model simpler (reserve then confirm)?

## Isolation anomalies and countermeasures

| Anomaly | Example | Countermeasure |
|---------|---------|----------------|
| Lost update | Saga A overwrites saga B's change while A is mid-flight | Semantic lock: state PENDING blocks or flags conflicting updates |
| Dirty read | Credit check reads an order amount that is later compensated | Read only committed business states; pessimistic view (treat pending as used) |
| Fuzzy read | Two reads of the same data differ within one saga | Reread value / version check before acting |

Other countermeasures: commutative updates (debit/credit amounts instead of setting balances), by-value routing
(high-risk requests use a different, more conservative flow).

## Failure matrix (Place Order)

| Failure | Handling |
|---------|----------|
| Reserve stock fails (out of stock) | Compensate step 1 (reject order); notify customer |
| Authorise payment declined | Release stock, reject order |
| Authorise times out (unknown outcome) | Query payment status by idempotency key before compensating |
| Capture fails transiently | Retry with backoff; pivot not passed until success |
| Capture fails permanently | Void authorisation, release stock, reject order |
| Create shipment fails | Retry (retriable); alert after N attempts; manual resolution queue |
| Compensation fails (release stock errors) | Retry indefinitely with backoff; alert; never drop |
| Duplicate command delivered | Idempotency key per saga step (saga ID + step) |

## Timeouts

Every step has a deadline (e.g. payment authorisation 30 s, warehouse confirmation 24 h); expiry triggers compensation or
escalation. The saga has an overall deadline.

## Saga state model

```
saga_id, type, status (RUNNING, COMPENSATING, COMPLETED, FAILED, STUCK), current_step, data (JSON), step_history,
started_at, deadline_at, updated_at, version
```
Persist after every transition; the orchestrator resumes from stored state after restarts.

## Sources

Hector Garcia-Molina and Kenneth Salem, "Sagas" (1987); Chris Richardson, *Microservices Patterns*, chapter 4 (step types,
countermeasures); Caitie McCaffrey, "Distributed Sagas" talk; Temporal documentation on sagas.
