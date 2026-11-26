# SLOs and Error Budgets

## SLIs

| Type | SLI | Measured at |
|------|-----|-------------|
| Availability | Good requests / valid requests (5xx and timeouts are bad) | Load balancer or edge |
| Latency | Requests faster than threshold / valid requests | Edge or server |
| Freshness | Data updated within X / all reads | Pipeline outputs |
| Correctness | Correct outputs / all outputs | Probes, reconciliation |

Prefer request-based SLIs over uptime pings; measure where users are (edge, client telemetry).

## Nines

| SLO | Per 30 days | Per year |
|-----|-------------|----------|
| 99% | 7.2 h | 3.65 d |
| 99.5% | 3.6 h | 1.83 d |
| 99.9% | 43.2 min | 8.76 h |
| 99.95% | 21.6 min | 4.38 h |
| 99.99% | 4.3 min | 52.6 min |
| 99.999% | 26 s | 5.3 min |

## Composite availability

Serial dependencies multiply: 99.99% x 99.95% x 99.9% = 99.84%. Redundancy helps only with independent failures:
three replicas at 99.95% give 1 - 0.0005^3, but a shared database, config push or region outage is a common cause.
A service can't promise more than its critical dependencies allow unless it degrades gracefully without them (cache,
queue and retry later).

## Error budget policy

| Budget state | Action |
|--------------|--------|
| > 50% left | Normal feature work, experiments |
| < 50% left | Extra review for risky changes |
| Exhausted | Freeze non-critical releases; reliability work until back within SLO |

Agree the policy with product leadership in advance.

## Burn-rate alerting (30-day window)

| Severity | Budget spent | Long window | Short window | Burn rate | Error rate at 99.9% |
|----------|--------------|-------------|--------------|-----------|---------------------|
| Page | 2% | 1 h | 5 min | 14.4 | 1.44% |
| Page | 5% | 6 h | 30 min | 6 | 0.6% |
| Ticket | 10% | 3 d | 6 h | 1 | 0.1% |
Alert when both windows exceed the burn rate (the short window makes alerts reset quickly after recovery).

```promql
(sum(rate(http_requests_total{code=~"5.."}[1h])) / sum(rate(http_requests_total[1h]))) > (14.4 * 0.001)
and
(sum(rate(http_requests_total{code=~"5.."}[5m])) / sum(rate(http_requests_total[5m]))) > (14.4 * 0.001)
```
