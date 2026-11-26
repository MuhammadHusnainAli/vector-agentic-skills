# Limiter Algorithms

## GCRA (token bucket equivalent) in Redis Lua

One key per limited subject; stores the "theoretical arrival time" (TAT).
```lua
-- KEYS[1] = limit key; ARGV: now_ms, emission_interval_ms (1000/rate), burst_tolerance_ms (interval * burst), cost
local now, T, tau, cost = tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3]), tonumber(ARGV[4])
local tat = tonumber(redis.call("GET", KEYS[1]) or now)
tat = math.max(tat, now)
local new_tat = tat + T * cost
local allow_at = new_tat - tau                  -- allows exactly `burst` requests at once
if now < allow_at then
  return {0, allow_at - now}                       -- limited; retry after this many ms
end
redis.call("SET", KEYS[1], new_tat, "PX", math.ceil(new_tat - now + tau))
return {1, 0}
```
Rate 100/s with burst 50: `T = 10 ms`, `tau = 10 * 50 = 500 ms` (50 requests at once, then one every 10 ms). Use Redis server time or a monotonic app clock
consistently; in Redis Cluster each key lives on one shard (good: no cross-slot calls).

## Sliding window counter

```
count = prev_window_count * (1 - elapsed_in_current / window) + current_window_count
```
Two counters per key (`INCR` current, read previous) in one Lua call; accurate within a few percent; cheap for quotas
per minute/hour.

## Keys and policies

| Subject | Key | Typical rule |
|---------|-----|--------------|
| API key / OAuth client | `rl:key:{key_id}:{rule}` | Plan rate, e.g. 100 req/s burst 200 |
| User | `rl:user:{user_id}` | Protects against one user hammering |
| Tenant | `rl:tenant:{tenant_id}` | Fairness in multi-tenant systems |
| IP (unauthenticated) | `rl:ip:{ip or /64 for IPv6}` | Login, signup, password reset |
| Endpoint class | `rl:key:{id}:write` | Writes stricter than reads |
| Global | `rl:global:{endpoint}` | Protect a fragile dependency |

Apply several rules; the request is limited if any rule rejects it. Return the most restrictive in headers.

## Response

```
HTTP/1.1 429 Too Many Requests
Retry-After: 2
RateLimit-Policy: 100;w=1;burst=200
RateLimit: limit=100, remaining=0, reset=2        (IETF draft; or the common X-RateLimit-Limit/Remaining/Reset)
Content-Type: application/problem+json
{"type": ".../rate_limited", "title": "Too many requests", "status": 429, "code": "rate_limited"}
```
Include headers on successful responses too, so clients can pace themselves before hitting the limit.

## Concurrency and cost limits

- Concurrency: `INCR inflight:{key}` with TTL safety, `DECR` in `finally`; reject when above the cap (or use a
  semaphore with leases).
- Cost: consume `cost` tokens (GraphQL query cost, batch size, export size) instead of 1.

## Client side (calling rate-limited APIs)

1. Configure a local token bucket at the vendor's published rate (shared via Redis if many instances use one key).
2. Read `RateLimit-Remaining`/`X-RateLimit-Remaining` and slow down proactively when low.
3. On 429: wait `Retry-After` (or exponential backoff with jitter), then retry once the bucket allows; never hammer.
4. Move bulk work to queues drained at the allowed rate; prioritise interactive calls.
5. Adaptive concurrency (AIMD): increase concurrency slowly on success, halve it on 429/503.
