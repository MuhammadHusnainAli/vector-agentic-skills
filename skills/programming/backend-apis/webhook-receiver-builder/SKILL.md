---
name: webhook-receiver-builder
description: "Build webhook endpoints that accept third-party events (Stripe, GitHub, Shopify, Slack, Twilio, internal services) reliably and safely at high volume: verify signatures over the raw body and reject stale timestamps, respond 2xx fast and process asynchronously through a durable queue, deduplicate by event ID, handle out-of-order delivery by fetching current state or comparing versions, retries and the sender's retry schedule, poison events and dead-lettering, replay and backfill, tenant routing, IP allow-lists as defence in depth, payload size limits, secret rotation, observability and local testing with CLIs and tunnels. Reviews receivers for parsing JSON before verifying signatures, slow synchronous processing, no deduplication, trusting event payloads for critical state, and returning errors for events they will never process. Use when adding or reviewing webhook endpoints."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Webhook Receiver Builder

Webhooks invert control: someone else decides when to call you, how often to retry, and in what order events arrive. A
receiver that does real work inside the request will time out, get retried, and do the work twice. One that parses JSON
before checking the signature has already lost the bytes the signature was computed over. One that trusts the payload
will happily process `invoice.paid` before `invoice.created`. This skill builds receivers in the standard shape: verify,
enqueue, acknowledge, then process idempotently.

## Trigger Conditions

Activate this skill when the user:
- Adds an endpoint for Stripe, GitHub, Shopify, Slack, Twilio or any provider's webhooks
- Has duplicate, missing or out-of-order webhook processing, or provider-side delivery failures
- Receives high webhook volume or bursts (backfills, replays)
- Reviews webhook security

Signature code per provider: [webhook-signature-verifier-writer](../webhook-signature-verifier-writer/SKILL.md). Stripe flows: [stripe-payment-integration-guide](../stripe-payment-integration-guide/SKILL.md).
Dedup design: [idempotency-key-designer](../idempotency-key-designer/SKILL.md).

## The Shape

```
POST /webhooks/stripe
 1. read raw body (bytes) with a size limit (e.g. 1 MB)
 2. verify signature + timestamp tolerance (5 min) using the raw bytes   -> 400 if invalid
 3. parse JSON; extract event id, type, created time, account/tenant
 4. INSERT INTO webhook_events (provider, event_id, ...) ON CONFLICT DO NOTHING   (dedupe)
 5. enqueue a job with the stored event ID (same transaction, or outbox)
 6. return 200 within ~1-2 s (no business logic here)
worker:
 7. load event; if processed -> skip
 8. fetch current state from the provider API when ordering matters (or compare versions/timestamps)
 9. apply change idempotently; mark processed; failures retry with backoff, then dead-letter
```

## Rules

| Rule | Why |
|------|-----|
| Verify on the raw body before parsing | Re-serialised JSON doesn't match the signature |
| Reject old timestamps (replay protection) | Captured requests can't be replayed later |
| Acknowledge fast; process asynchronously | Providers time out (often 10-30 s) and retry, multiplying work |
| Deduplicate by provider event ID | Every provider delivers at least once |
| Don't assume order; re-fetch or version-check | Retries and parallel delivery reorder events |
| Return 2xx for events you ignore | Otherwise providers retry for days and may disable the endpoint |
| Secrets per endpoint, rotated with overlap | Leaks and rotations without downtime |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| WH001 | high | No signature verification, or verification after JSON parsing |
| WH002 | high | Business processing inside the request (slow; duplicates on retry) |
| WH003 | high | No deduplication by event ID |
| WH004 | medium | Critical state taken from payload order without version checks or re-fetch |
| WH005 | medium | No timestamp tolerance check |
| WH006 | medium | Non-2xx for unhandled event types |
| WH007 | medium | No dead-letter handling or replay tool |
| WH008 | low | No size limit, logging of full payloads with personal data |

## Output

Endpoint code for the framework, event table and queue wiring, worker with idempotent handlers per event type, ordering
strategy, retry/DLQ setup, local testing instructions, monitoring and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [receiver-implementation.md](references/receiver-implementation.md) | Raw body access per framework, event table, enqueue, worker, ordering strategies, ignored events |
| [webhook-operations.md](references/webhook-operations.md) | Volume and bursts, provider retry schedules, replay and backfill, secret rotation, monitoring, local testing |
