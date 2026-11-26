# Consumer Idempotency

Brokers deliver at least once; webhook senders retry; jobs run twice. Every consumer with side effects needs one of these.

## 1. Natural idempotency

Make the operation idempotent by construction:
- `UPSERT` with the event's state rather than incrementing (`SET status = 'paid'`, not `balance = balance + x`).
- Conditional updates: `UPDATE orders SET status = 'shipped' WHERE id = :id AND status = 'paid'`.
- Version checks: apply an event only if `event.version = current_version + 1` (also gives ordering).
- Deterministic IDs: create records with IDs derived from the event (`payment_id = hash(event_id)`) + unique constraint.

## 2. Inbox (processed-message table)

```sql
CREATE TABLE inbox (consumer text, message_id text, processed_at timestamptz DEFAULT now(), PRIMARY KEY (consumer, message_id));
```
In the consumer's transaction: insert into inbox (conflict -> duplicate, skip), apply changes, commit, then ack.
Retention: longer than the maximum redelivery window (broker retention, retry schedules, webhook retry period).

## 3. Dedup cache (Redis)

`SET dedup:{consumer}:{message_id} 1 NX EX 86400` before processing; if it returns nil, skip. Cheaper but not atomic
with database side effects: set it after success, and keep the side effect itself naturally idempotent.

## Derived keys across services

When a consumer calls another API with side effects, pass an idempotency key derived from the message:
`Idempotency-Key: {consumer}:{message_id}:{step}`. A redelivered message then produces the same downstream key, and the
downstream service dedupes.

## Counting and aggregation

Increments are not idempotent. Options: store per-event contributions keyed by event ID and sum them, or use the inbox
pattern in the same transaction as the increment.

## Choosing

| Situation | Approach |
|-----------|----------|
| Consumer writes to its own database | Inbox in the same transaction, or natural idempotency |
| Consumer calls external APIs | Derived idempotency keys + record of completed steps |
| Very high throughput, side effects naturally idempotent | Natural idempotency only |
| Email/notification sending | Record "sent" per (message, recipient) with a unique constraint |
