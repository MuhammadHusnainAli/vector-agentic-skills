# Rate Limits at Scale (up to 1M requests per second)

A Redis round trip per request at 1M rps means 1M Lua calls per second: possible with a large Redis Cluster, but
expensive, and it adds latency and a hard dependency to every request. Layer the limits instead.

## Layers

| Layer | Purpose | Mechanism |
|-------|---------|-----------|
| Edge / CDN / WAF | Abuse, bots, per-IP floods | Provider rate limiting rules; never reaches origin |
| API gateway | Per API key / tenant plan limits | Local buckets + global coordination |
| Service | Business limits (e.g. 5 password resets/hour) | Redis exact limiters (low volume) |
| Dependency protection | Concurrency caps, load shedding | In-process semaphores, adaptive concurrency |

## Local buckets with global sync

For high-volume keys:
- Each gateway instance keeps an in-memory token bucket per key with a share of the global rate
  (`rate / N instances`), refreshed by periodically reporting usage and fetching the global picture (e.g. every 100-500 ms).
- Or "lease" tokens in batches from Redis: an instance takes 100 tokens at a time, serving them locally (`DECRBY`
  in Lua), cutting Redis calls by 100x.
- Accept small overshoot (a few percent) in exchange for no per-request network call.
- Envoy global rate limit service, Kong/Tyk cluster strategies, and cloud gateways implement variants of this.

## Hot keys

One very large customer at 200k rps on a single Redis key overloads one shard: shard the key (`rl:key:{id}:{0..7}`, each
with rate/8, request picks one by hash of request ID), or rely on local buckets for that customer.

## Multi-region

- Limits per region (rate split by region traffic share) avoid cross-region calls per request.
- Global quotas (monthly) aggregated asynchronously from usage events; enforcement can lag by minutes.

## Failure policy

| Limiter store state | Behaviour |
|---------------------|-----------|
| Healthy | Normal |
| Slow (> few ms) | Short timeout; fall back to local buckets |
| Down | Fail open with conservative local limits per instance; alert |
| Overloaded service (not limiter) | Load shedding: 503 + Retry-After by priority class |

Failing closed (rejecting everything when Redis is down) turns a cache outage into a full outage; do it only for
security-critical limits (login brute force).

## Testing

- Unit tests of the algorithm with a fake clock (bursts, steady rate, boundary behaviour).
- Concurrency tests: many parallel requests never exceed the limit beyond the designed overshoot.
- Load tests at target RPS measuring limiter latency and Redis CPU.
- Chaos: Redis latency and outage -> verify fail-open behaviour.

## Monitoring

Limited requests by rule and key (top N), keys near their limit, limiter decision latency, Redis ops and CPU, local vs
global decisions, overshoot measured against intended limits.
