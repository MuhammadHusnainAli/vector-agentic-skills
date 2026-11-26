# Distributed Implementation

## GCRA in Redis (Lua)

```lua
-- KEYS[1] key; ARGV: now_ms, emission_interval_ms (window/limit), burst_tolerance_ms ((capacity-1) x interval)
local tat = tonumber(redis.call('GET', KEYS[1]) or ARGV[1])
local now, T, tau = tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3])
tat = math.max(tat, now)
local allow_at = tat - tau
if now < allow_at then
  return {0, allow_at - now}                    -- rejected, retry after (ms)
end
local new_tat = tat + T
redis.call('SET', KEYS[1], new_tat, 'PX', math.ceil(new_tat - now + T))
return {1, 0}
```
One key per client, one round trip, atomic. Use the server's time (`redis.call('TIME')`) or a consistent clock source to
avoid client clock skew.

## Sliding window counter in Redis

```lua
-- KEYS[1] current window key, KEYS[2] previous window key; ARGV: limit, window_ms, elapsed_ms_in_window
local cur = tonumber(redis.call('GET', KEYS[1]) or '0')
local prev = tonumber(redis.call('GET', KEYS[2]) or '0')
local est = prev * (1 - tonumber(ARGV[3]) / tonumber(ARGV[2])) + cur
if est >= tonumber(ARGV[1]) then return 0 end
redis.call('INCR', KEYS[1]); redis.call('PEXPIRE', KEYS[1], 2 * tonumber(ARGV[2]))
return 1
```
Put both keys in the same hash slot (`{client}:w:123`) for Redis Cluster.

## Very high rates

- Local token buckets per node with a share of the global limit (limit / nodes), periodically rebalanced from global
  usage; or local pre-check + batched global increments (e.g. sync every 100 ms).
- Envoy: local rate limit filter + global rate limit service (descriptor-based, Redis-backed).

## Gateway configs

| Gateway | Feature |
|---------|---------|
| NGINX | `limit_req_zone` (leaky bucket, per node) |
| Envoy | local_ratelimit, ratelimit service |
| Kong | rate-limiting plugin (local, cluster, redis policies) |
| AWS API Gateway | Usage plans (token bucket: rate + burst) per API key |
| Cloudflare | Rate limiting rules at the edge |

## Response contract

```
HTTP/1.1 429 Too Many Requests
Retry-After: 12
RateLimit-Policy: "default";q=1000;w=60
RateLimit: "default";r=0;t=12
Content-Type: application/problem+json
```
(IETF httpapi RateLimit header fields draft; many APIs also send `X-RateLimit-Limit/Remaining/Reset`.)

## Sources

Brandur Leach, "Rate limiting, cells, and GCRA"; Cloudflare, "How we built rate limiting capable of scaling to millions of
domains" (sliding window counter); Stripe, "Scaling your API with rate limiters"; IETF draft-ietf-httpapi-ratelimit-headers.
