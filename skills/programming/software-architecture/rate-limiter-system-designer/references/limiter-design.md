# Limiter Design

## Policy table

| Key | Route | Limit | Window | Algorithm | Burst | On limit | Fail mode |
|-----|-------|-------|--------|-----------|-------|----------|-----------|
| API key | all | 1,000 | 1 min | GCRA | 100 | 429 | open |
| API key | POST /payments | 10 | 1 s | sliding counter | 0 | 429 | closed |
| IP | /login | 5 | 1 min | sliding log | 0 | 429 + captcha | closed |
| Tenant | all | 10M | 1 month | fixed window (quota) | n/a | 429 quota_exceeded | open |

## Layering

1. Edge/CDN/WAF: coarse per-IP limits and bot protection; absorbs floods before they reach you.
2. API gateway: per API key/tenant limits and tiers.
3. Service: business limits (payments per account), protecting specific resources.
4. Concurrency limits (in-flight requests) and load shedding protect capacity regardless of who sends traffic.

## Multi-region

| Approach | Accuracy | Latency |
|----------|----------|---------|
| Per-region limits (limit / regions, or weighted) | Approximate; users can exceed by spreading | Local |
| Central store in one region | Exact | Cross-region round trip per request: usually unacceptable |
| Local counting + async sync (gossip, CRDT counters) | Overshoot bounded by sync interval x rate | Local |

Most public APIs accept approximate global limits.

## Interview walkthrough

Requirements (keys, limits, scale: e.g. 1M rps across 100 nodes, 10M keys) -> algorithm (token bucket/GCRA for API
limits) -> storage (Redis Cluster, ~16-32 bytes per key, 10M keys ~ hundreds of MB) -> atomicity (Lua) -> latency budget
(< 1 ms in-region) -> failure mode -> headers -> monitoring -> hot-key mitigation (local pre-limiter for the noisiest
keys).

## Choosing parameters

- Burst capacity from legitimate client behaviour (page loads fire 20 requests at once).
- Windows longer than a second smooth noise; per-second limits protect backends.
- Run limiter_sim.py on a day of real traffic before enforcing: count how many legitimate clients would be rejected.
- Shadow mode first: log would-be rejections without enforcing.
