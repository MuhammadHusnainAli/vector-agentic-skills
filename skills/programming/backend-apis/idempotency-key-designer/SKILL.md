---
name: idempotency-key-designer
description: "Make retried requests and redelivered messages safe: Idempotency-Key headers for POST and PATCH (the IETF draft and Stripe's model), key scope per client and endpoint, request fingerprints to reject key reuse with a different body, storing in-progress and completed responses atomically, concurrent duplicates (lock or 409), replaying the original response, expiry windows, idempotent consumers for queues and webhooks (inbox tables, natural idempotency, conditional writes), idempotency across service calls with derived keys, storage choices (database unique constraints vs Redis) and their cost at very high request rates. Reviews designs for keys without request fingerprints, check-then-act races, responses not stored, keys that never expire and non-idempotent consumers. Use when adding retries, payment or order creation, message consumers or webhook handlers."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Idempotency Key Designer

Networks time out after the server did the work. Clients retry, load balancers retry, message brokers redeliver,
webhook senders resend. Without idempotency every one of those becomes a duplicate charge, order or email. With it, a
retry returns the original result. The idea is simple. The details are where implementations fail: two concurrent
retries racing, a reused key with a different body, a crash between doing the work and saving the response. This skill
designs idempotency for HTTP APIs and for message consumers.

## Trigger Conditions

Activate this skill when the user:
- Adds `Idempotency-Key` support to an API, or designs payment/order creation
- Makes queue consumers, jobs or webhook handlers safe against redelivery
- Adds client retries and needs the server side to be safe
- Has duplicate side effects from retries

Retry policies: [retry-backoff-policy-designer](../retry-backoff-policy-designer/SKILL.md). Webhooks: [webhook-receiver-builder](../webhook-receiver-builder/SKILL.md). Outbox and inbox:
[outbox-pattern-implementer](../outbox-pattern-implementer/SKILL.md).

## HTTP Flow

```
POST /payments  Idempotency-Key: 8e03978e-40d5-43e8-bc93-6894a57f9324
1. Scope key = (client/account ID, endpoint, key)
2. Fingerprint = SHA-256(canonical request body + relevant params)
3. INSERT record (scope key, fingerprint, status='in_progress', locked_until) -- unique constraint
   - conflict & completed & same fingerprint  -> replay stored status + body (+ header Idempotent-Replayed: true)
   - conflict & different fingerprint          -> 422 idempotency_key_reused
   - conflict & in_progress (not expired)      -> 409 idempotency_key_in_progress (Retry-After: 1)
4. Do the work (in the same DB transaction as the record when possible)
5. UPDATE record SET status='completed', response_status, response_body
6. Expire records after 24 h (or the documented window)
```

## Rules

| Rule | Why |
|------|-----|
| Insert-first with a unique constraint (never check-then-insert) | Concurrent duplicates race past a check |
| Store the fingerprint; reject the same key with a different request | Prevents accidental key reuse from doing different work |
| Store the final response and replay it | Clients get the same answer, including errors that are final |
| Don't store responses for failures that should be retried (5xx before side effects) | Let the retry do the work |
| Save the record in the same transaction as the side effect when it's in the same database | Crash safety |
| For external side effects, pass a derived idempotency key downstream | The provider dedupes the retry too |
| Keys expire after a documented window | Bounded storage |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| ID001 | high | Check-then-insert race (no unique constraint/atomic insert) |
| ID002 | high | Key accepted with a different request body (no fingerprint) |
| ID003 | high | Message/webhook consumers not idempotent under redelivery |
| ID004 | medium | Response not stored, so retries re-execute after success |
| ID005 | medium | No handling of concurrent in-progress duplicates |
| ID006 | medium | Downstream calls not given derived idempotency keys |
| ID007 | low | Keys never expire, or expiry not documented |

## Output

Key semantics for the API docs, the data model, middleware/handler code for the stack, consumer dedup design, expiry
policy and storage sizing, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [http-idempotency.md](references/http-idempotency.md) | Schema, middleware implementation, fingerprints, concurrency, replay rules, client guidance, storage at scale |
| [consumer-idempotency.md](references/consumer-idempotency.md) | Inbox tables, natural idempotency, conditional writes, derived keys across services, dedup windows |
