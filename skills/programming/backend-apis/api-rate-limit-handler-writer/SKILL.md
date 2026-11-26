---
name: api-rate-limit-handler-writer
description: "Implement rate limiting on both sides of an API: enforcing limits on your own API (token bucket, GCRA, sliding window counter, concurrency limits, per key/user/IP/tenant/endpoint, cost-based limits) with correct 429 responses and RateLimit/Retry-After headers, distributed enforcement with Redis Lua scripts, and designs that hold at hundreds of thousands to a million requests per second (edge limits, local token buckets with periodic global sync, sharded counters, fail-open policies); and respecting limits when calling other APIs (client-side buckets matching published quotas, reading rate-limit headers, Retry-After backoff, adaptive concurrency, queueing bulk work, multi-instance coordination). Reviews implementations for fixed windows that allow double bursts, per-instance limits mistaken for global ones, missing headers, retry storms after 429s, Redis round trips per request at extreme scale and fail-closed outages. Use when adding rate limits, quotas or throttling, or integrating with rate-limited APIs."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# API Rate Limit Handler Writer

Rate limits protect capacity, enforce fairness and plans, and stop abuse, but only if they're correct under
concurrency and cheap enough to run on every request. A fixed-window counter lets a client send double the limit across
a window boundary. A per-instance limiter on 50 pods quietly allows 50 times the intended rate. A Redis round trip on
every request at 1M rps needs its own cluster. On the client side, ignoring `Retry-After` gets your API key banned. This
skill builds limiters that are correct, observable and scale to extreme traffic, and clients that behave when limited.

## Trigger Conditions

Activate this skill when the user:
- Adds rate limits, quotas or throttling to an API or gateway
- Chooses a rate-limiting algorithm or a distributed implementation
- Calls third-party APIs with published limits, or gets 429s from them
- Needs limits that work at very high request rates or across regions

Capacity planning: [rest-api-endpoint-designer](../rest-api-endpoint-designer/SKILL.md). Retries after 429: [retry-backoff-policy-designer](../retry-backoff-policy-designer/SKILL.md). Per-key limits
for API keys: [api-key-management-designer](../api-key-management-designer/SKILL.md).

## Choosing an Algorithm

| Algorithm | Behaviour | Use |
|-----------|-----------|-----|
| Token bucket / GCRA | Sustained rate with a burst allowance; smooth | Default for API limits |
| Sliding window counter | Weighted previous + current window; close to exact, cheap | Requests per minute/hour quotas |
| Sliding window log | Exact, stores every timestamp | Low-volume, exact limits (login attempts) |
| Fixed window | Cheap; up to 2x burst at window edges | Coarse daily quotas only |
| Concurrency limit | Max in-flight requests | Expensive endpoints, protecting dependencies |
| Cost-based | Requests consume points by cost | GraphQL, bulk endpoints |

## Workflow

```
1. KEYS      -> what to limit by: API key, user, tenant, IP (unauthenticated), endpoint class (references/limiter-algorithms.md)
2. POLICY    -> rate + burst per plan and endpoint class; concurrency caps for expensive endpoints
3. WHERE     -> edge/gateway for abuse and per-key limits; service for business limits
4. IMPLEMENT -> GCRA/token bucket in Redis Lua, or local buckets with global sync at extreme scale (references/limits-at-scale.md)
5. RESPOND   -> 429 + Retry-After + RateLimit headers + problem body; 503 for overload shedding
6. FAILURE   -> fail open (with local fallback limits) if the limiter store is down
7. CLIENTS   -> calling others: client bucket, header-driven pacing, Retry-After, queue bulk work
8. OBSERVE   -> limited requests by key and rule, near-limit clients, limiter latency
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| RL001 | high | Per-instance limiter used as if it were global |
| RL002 | high | Non-atomic read-modify-write on counters (races allow overruns) |
| RL003 | high | Limiter store outage blocks all traffic (fail-closed without a reason) |
| RL004 | medium | Fixed windows where bursts at boundaries matter |
| RL005 | medium | 429 without Retry-After or rate-limit headers |
| RL006 | medium | Client retries 429s immediately or ignores Retry-After |
| RL007 | medium | Remote store round trip per request at very high RPS without local batching |
| RL008 | low | No metrics on who is being limited |

## Output

Limit policy table, algorithm and implementation for the stack (Lua scripts, middleware), response format, failure
behaviour, client-side handling code, scale design and monitoring.

## Additional Resources

| File | Content |
|------|---------|
| [limiter-algorithms.md](references/limiter-algorithms.md) | Algorithms with Redis Lua (GCRA, sliding window), keys and policies, headers, concurrency and cost limits, client side |
| [limits-at-scale.md](references/limits-at-scale.md) | 1M rps designs: edge limits, local buckets with sync, sharding, hot keys, multi-region, fail-open, testing |
