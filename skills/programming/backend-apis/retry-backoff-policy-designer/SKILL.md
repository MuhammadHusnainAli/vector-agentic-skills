---
name: retry-backoff-policy-designer
description: "Design retry policies that recover from transient failures without causing retry storms: what is safe to retry (idempotency, status codes, error types), exponential backoff with full, equal or decorrelated jitter, caps, attempt limits within the caller's deadline, Retry-After, retry budgets and token buckets, retrying at one layer only, hedged requests, circuit breakers, and configuration in common libraries (tenacity, Polly, Resilience4j, gRPC service config, AWS SDK, cockatiel, go retry packages). Ships retry_sim.py, which prints delay schedules per strategy, p50/p99 time until giving up, the requests sent per call during failures and the multiplication across stacked layers, with warnings for amplification, deadline overruns, missing jitter, too many attempts without a budget and uncapped backoff. Use when adding retries to clients, services, jobs or SDKs, or after an outage made worse by retries."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Retry & Backoff Policy Designer

Retries turn transient failures into successes, and turn a dependency's bad minute into an outage when everyone does
them wrong. Three layers that each retry three times send 27 requests to a struggling database for every user request.
Clients without jitter retry in lockstep and hit the recovering service all at the same moment. Retries that ignore the
caller's deadline keep working long after the user has gone. This skill designs retry policies with the arithmetic
visible, using `scripts/retry_sim.py`.

## Trigger Conditions

Activate this skill when the user:
- Adds retries to an HTTP/gRPC client, SDK, job or message consumer
- Configures a retry library or service mesh retry policy
- Had an incident where retries amplified load (retry storm, thundering herd)
- Asks which errors to retry, how many times and how long to wait

Idempotency for safe retries: [idempotency-key-designer](../idempotency-key-designer/SKILL.md). Rate-limited APIs: [api-rate-limit-handler-writer](../api-rate-limit-handler-writer/SKILL.md). Vendor
clients: [third-party-api-client-generator](../third-party-api-client-generator/SKILL.md).

## Workflow

```
1. SAFE?     -> retry only idempotent operations or those with idempotency keys (references/retry-rules.md)
2. WHICH     -> transient errors only: timeouts, connection errors, 502/503/504, 429, gRPC UNAVAILABLE
3. WHERE     -> one layer retries (usually the closest to the failure or the edge); others don't
4. POLICY    -> full or decorrelated jitter, base 50-200 ms, cap 2-30 s, 2-4 attempts, honour Retry-After
5. DEADLINE  -> python scripts/retry_sim.py ... --deadline-ms D (p99 give-up time within the deadline)
6. BUDGET    -> retry budget (<= 10-20% extra load) and circuit breaker (references/library-configs.md)
7. OBSERVE   -> retries per call, retry rate, budget exhaustion, breaker state
```

## Rules

| Rule | Why |
|------|-----|
| Always jitter | Synchronised retries create load spikes that keep the dependency down |
| Retry at one layer | Retries multiply across layers |
| Bounded attempts inside the caller's deadline | Work after the caller gave up is wasted load |
| Respect Retry-After / RetryInfo | The server knows when it can take traffic again |
| Use a retry budget | Caps extra load during widespread failures |
| Never retry non-idempotent calls without a key | Duplicates cost money and trust |
| Don't retry what can't succeed (4xx, validation, auth) | Pure waste |

## Warnings (retry_sim.py)

| Code | Meaning |
|------|---------|
| RB001 | Amplification across layers above the limit |
| RB002 | p99 time to exhaust retries exceeds the deadline |
| RB003 | No jitter |
| RB004 | Many attempts without a retry budget |
| RB005 | Backoff cap above 60 s |

## Scripts

```bash
python scripts/retry_sim.py --strategy full --base-ms 100 --cap-ms 5000 --attempts 4 --timeout-ms 1000 --deadline-ms 10000
python scripts/retry_sim.py --strategy full --attempts 3 --layers 3,3 --budget 0.1      # stacked layers with budgets
```
Seeded jitter (`--seed`) keeps output reproducible. Exit codes: 0 policy fine, 1 warnings, 2 bad arguments.

## Output

Retry policy per dependency (errors, attempts, strategy, base, cap, budget, timeout), library configuration, layering
decision, simulation results and monitoring.

## Additional Resources

| File | Content |
|------|---------|
| [retry-rules.md](references/retry-rules.md) | What to retry, jitter strategies compared, budgets, hedging, circuit breakers, layering, at-scale effects |
| [library-configs.md](references/library-configs.md) | tenacity, Polly, Resilience4j, gRPC service config, AWS SDK, cockatiel, Go, Envoy/Istio retry settings |
