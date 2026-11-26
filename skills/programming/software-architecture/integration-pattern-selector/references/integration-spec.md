# Integration Spec

## Template

```markdown
## Integration: Orders -> Warehouse (WMS)
Owner (producer): Checkout team   Owner (consumer): Logistics team
Purpose: warehouse picks and ships paid orders
Style: events (Kafka topic orders.order-paid.v1) + REST callback for shipment status
Data: orderId, lines (sku, qty), shipping address, priority; no payment data
Volume: 50k/day, peak 30/s; Latency need: < 5 min to WMS
Contract: schema link (registry subject), versioning rule (additive within v1)
Delivery: at-least-once; WMS dedupes by orderId
Errors: invalid address -> DLQ + ticket to support; WMS down -> events wait in Kafka (7-day retention)
Reconciliation: nightly count of paid orders vs WMS orders; alert on mismatch > 0
Security: mTLS + service identity; PII retention 90 days in WMS
Observability: correlation ID = orderId; dashboard: lag, DLQ depth, reconciliation result
Runbook: replay from offset, fix DLQ messages, contact for WMS on-call
```

## SaaS and partner checklist

- [ ] Auth method (OAuth client credentials, API keys rotation, mTLS)
- [ ] Rate limits and quotas; bulk APIs for large volumes
- [ ] Webhooks: signature verification, retries, ordering, replay endpoint
- [ ] Sandbox environment and test data
- [ ] Data residency and DPA
- [ ] Change notification policy (API versioning, deprecation notice period)
- [ ] Support/escalation contacts and SLAs

## Error handling matrix

| Error | Retry? | Action |
|-------|--------|--------|
| Timeout / 5xx / connection error | Yes, backoff + jitter | Then DLQ |
| 429 rate limited | Yes, honour Retry-After | Slow down producer |
| 4xx validation | No | DLQ + notify data owner |
| Duplicate | No | Acknowledge (idempotent) |
| Schema version unknown | No | DLQ; alert producer |

## Reconciliation

For money, inventory and anything legally relevant: periodic comparison of counts/sums/IDs between systems, with an owner
for mismatches. Integrations fail silently in ways retries don't catch.
