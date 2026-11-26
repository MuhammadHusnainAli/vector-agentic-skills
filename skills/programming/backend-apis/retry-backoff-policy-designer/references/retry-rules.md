# Retry Rules

## What to retry

| Failure | Retry? |
|---------|--------|
| Connection refused/reset, DNS failure, TLS handshake timeout | Yes (request likely not processed) |
| Read timeout | Only if idempotent or keyed (request may have been processed) |
| HTTP 408, 429, 502, 503, 504 | Yes (429/503: after Retry-After) |
| HTTP 500 | Usually no (bug); maybe once for known-flaky dependencies |
| HTTP 4xx (400, 401, 403, 404, 409, 422) | No |
| gRPC UNAVAILABLE, RESOURCE_EXHAUSTED (with delay), ABORTED (re-run the read-modify-write) | Yes |
| gRPC DEADLINE_EXCEEDED | Only if idempotent and time remains |
| Database deadlock / serialization failure | Yes (rerun the whole transaction) |

## Jitter strategies (Marc Brooker, AWS Architecture Blog)

| Strategy | Formula | Notes |
|----------|---------|-------|
| Full jitter | `random(0, min(cap, base * 2^n))` | Lowest total work; recommended default |
| Equal jitter | `exp/2 + random(0, exp/2)` | Keeps a minimum wait |
| Decorrelated jitter | `min(cap, random(base, prev * 3))` | Good spread, no attempt counter needed |
| No jitter | `min(cap, base * 2^n)` | Avoid: clients synchronise |

## Retry budgets

Allow retries only while retries <= X% of recent requests (e.g. 10-20%), tracked per client per dependency (token bucket:
each request adds 0.1 tokens, each retry costs 1). During a full outage, traffic grows by at most X% instead of N times.
gRPC `retryThrottling`, Finagle, Envoy `retry_budget` and Linkerd implement this.

## Layering

```
browser -> edge -> API gateway -> service A -> service B -> database
```
Pick one place to retry each kind of failure (often the caller nearest the failing dependency, with a budget). Edges and
gateways usually shouldn't retry non-idempotent requests at all. Multiplying 3 attempts at 3 layers = 27x load on the
deepest dependency during an outage.

## Hedging

For latency-sensitive idempotent reads: send a second request if the first hasn't answered by the p95 latency; take the
first response, cancel the other. Adds ~5% load, cuts tail latency. Use with budgets; never for writes.

## Circuit breakers

Stop calling a dependency that is clearly failing; fail fast and probe periodically. Retries handle blips; breakers handle
outages. Without a breaker, retries keep hammering a dead dependency.

## At scale

- At 1M rps, a 1% failure rate with 3 attempts is 20k extra requests/s; a full outage of a dependency with unbudgeted
  retries can triple its load just as it tries to recover.
- Jitter matters more with more clients: thousands of instances backing off identically produce synchronised waves.
- Metrics: retry rate per dependency, budget exhaustion, attempts histogram.
