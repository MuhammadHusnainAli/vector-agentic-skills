# Webhook Operations

## Volume and bursts

- Providers can burst (backfills, replays, outages ending): the receiver only verifies and enqueues, so it scales
  horizontally and cheaply; workers drain at their own pace.
- Separate queues per provider so a Shopify flood doesn't delay Stripe payment events.
- Rate-limit outbound API calls from workers (re-fetching objects) per provider limits.

## Provider retry behaviour (verify current docs)

| Provider | Retries |
|----------|---------|
| Stripe | Retries for up to 3 days with exponential backoff (live mode); endpoints failing persistently can be disabled |
| GitHub | Doesn't auto-retry failed deliveries; redeliver from the UI/API |
| Shopify | Retries several times over hours; persistent failures remove the subscription |
| Slack Events API | Retries up to 3 times; expects a response within 3 seconds |

Design for the strictest: answer fast, always 2xx when stored.

## Replay and backfill

- Keep stored events (e.g. 30 days) to re-run processing after a bug fix (`UPDATE webhook_events SET processed_at = NULL WHERE ...`).
- For missed events (endpoint down beyond retries), reconcile with the provider's list APIs (Stripe `events` list,
  GitHub redelivery API).
- Periodic reconciliation jobs catch anything webhooks missed for critical data (payments, subscriptions).

## Secret rotation

Providers support multiple active secrets or rolling secrets: accept signatures from either the old or new secret during
the overlap, then remove the old one.

## Defence in depth

- IP allow-lists where providers publish ranges (Stripe, GitHub meta API), never instead of signatures.
- Size limits, request timeouts, rate limits per source.
- Don't log full payloads containing personal or card-related data.

## Monitoring

| Metric | Alert on |
|--------|----------|
| Signature failures | Spike (secret mismatch or attack) |
| Receive -> processed latency | Above SLO |
| Unprocessed events / dead letters | Growing |
| Handler errors by event type | New errors after deploys |
| Provider delivery dashboard failures | Any sustained failures |

## Local testing

- `stripe listen --forward-to localhost:3000/webhooks/stripe` and `stripe trigger payment_intent.succeeded`.
- Tunnels (ngrok, Cloudflare Tunnel) for providers without CLIs; use test-mode secrets.
- Contract tests with recorded real payloads (scrubbed) per event type.
