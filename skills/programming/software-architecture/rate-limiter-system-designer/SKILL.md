---
name: rate-limiter-system-designer
description: "Design a distributed rate limiter for APIs and internal services: requirements (per user, API key, IP, tenant, endpoint; limits per second to per day; hard vs soft), algorithm choice with their real behaviour (token bucket/GCRA, leaky bucket, fixed window, sliding log, sliding window counter), where to enforce (edge/CDN, API gateway, service middleware, sidecar), shared state in Redis with atomic Lua scripts, local and hybrid limiters for very high request rates, multi-region accuracy vs latency, fail-open vs fail-closed, response headers and 429 semantics, quotas and tiers, and protecting against hot keys. Ships limiter_sim.py, which runs all four algorithms against a trace or synthetic traffic with bursts and reports admitted, rejected and the most admitted in any sliding window, exposing fixed-window boundary bursts and token-bucket burst allowance. Reviews designs for non-atomic check-then-increment and limiters as single points of failure. Use when designing or reviewing rate limiting."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Rate Limiter System Designer

A rate limiter protects capacity and enforces commercial quotas, and every algorithm leaks in its own way. A fixed window
of 100 per minute admits 200 in two seconds around the minute boundary. A token bucket with capacity equal to the limit
admits nearly twice the limit in a sliding window: a full bucket plus a window's refill. A Redis check-then-increment
without atomicity lets concurrent requests slip through. This skill turns requirements into a policy, picks the algorithm
whose behaviour matches, and designs enforcement that stays fast and available at scale. `scripts/limiter_sim.py` shows
each algorithm's behaviour on real or synthetic traffic.

## Trigger Conditions

Activate this skill when the user:
- Designs rate limiting or quotas for an API, gateway or internal service
- Chooses between token bucket, sliding window and fixed window
- Scales a limiter across nodes or regions
- Answers the "design a rate limiter" interview question

Client side (respecting others' limits): [api-rate-limit-handler-writer](../../backend-apis/api-rate-limit-handler-writer/SKILL.md). Gateway placement: [api-gateway-pattern-designer](../api-gateway-pattern-designer/SKILL.md).

## Algorithms

| Algorithm | State per key | Behaviour | Fits |
|-----------|---------------|-----------|------|
| Token bucket / GCRA | 2 numbers (or 1 timestamp for GCRA) | Allows bursts up to capacity, then the refill rate; up to ~2x the limit in a sliding window when capacity = limit | APIs where short bursts are fine |
| Leaky bucket (queue) | Queue | Smooths output to a constant rate; adds delay | Shaping traffic to a fragile backend |
| Fixed window | 1 counter | Up to 2x at window boundaries | Daily/monthly quotas, cheap coarse limits |
| Sliding log | Timestamps (up to limit) | Exact, never above the limit in any window | Low limits, strict compliance |
| Sliding window counter | 2 counters | Close approximation, small overshoot | High-volume APIs |

## Workflow

```
1. POLICY    -> who is limited (key), limits and windows, burst tolerance, hard vs soft, tiers (references/limiter-design.md)
2. ALGORITHM -> table above; check behaviour: python scripts/limiter_sim.py --limit L --window W --trace t.txt
3. PLACE     -> edge/CDN (IP, abuse), gateway (API keys, tiers), service (business limits), local + global layering
4. STATE     -> Redis with atomic Lua (references/distributed-implementation.md); local buckets for > 100k rps per key
5. FAILURE   -> fail open for availability or closed for protection, per limit; timeouts on the limiter call
6. CONTRACT  -> 429 + Retry-After, RateLimit headers, documentation per tier
7. OBSERVE   -> rejections per key/route, limiter latency, Redis load, hot keys
```

## Script Findings (limiter_sim.py)

| Code | Severity | Meaning |
|------|----------|---------|
| LS001 | warning | An algorithm admitted more than the limit in some sliding window |
| LS002 | info | Algorithms disagree on more than 5% of requests |

## Scripts

```bash
python scripts/limiter_sim.py --limit 100 --window 60 --trace requests.txt            # "TIMESTAMP [KEY]" per line
python scripts/limiter_sim.py --limit 10 --window 1 --poisson 8 --seconds 30 --burst 25@10.95 --seed 7
python scripts/limiter_sim.py --limit 10 --window 1 --capacity 5 --poisson 8 --seconds 30 --json
```
Exit codes: 0 simulated, 2 bad arguments or unreadable trace.

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| RL001 | high | Non-atomic read-check-increment in shared state |
| RL002 | high | Limiter outage takes the API down (no timeout, no fail-open decision) |
| RL003 | medium | Fixed window used where boundary bursts hurt the backend |
| RL004 | medium | Limits keyed only by IP for authenticated APIs (NAT, shared IPs) |
| RL005 | medium | 429 without Retry-After / rate-limit headers |
| RL006 | low | Limits not documented per tier |

## Output

Policy table, algorithm choice with simulation evidence, enforcement architecture, Redis/Lua or gateway configuration,
failure behaviour, response contract and monitoring.

## Additional Resources

| File | Content |
|------|---------|
| [limiter-design.md](references/limiter-design.md) | Requirements, policy table, layering, multi-region, quotas and tiers, interview walkthrough |
| [distributed-implementation.md](references/distributed-implementation.md) | Redis Lua for GCRA and sliding window, local+global hybrid, gateway configs, headers, sources |
