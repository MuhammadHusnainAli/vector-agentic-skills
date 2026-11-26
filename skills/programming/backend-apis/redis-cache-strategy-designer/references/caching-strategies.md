# Caching Strategies

## Patterns

| Pattern | How | Use |
|---------|-----|-----|
| Cache-aside | App reads cache; on miss reads DB and fills; on write updates DB and deletes the key | Default |
| Read-through | Cache library loads from DB on miss | Same as cache-aside, hidden in a library |
| Write-through | Writes go to cache and DB synchronously | Data read right after writes; small sets |
| Write-behind | Writes to cache, flushed to DB asynchronously | Counters, analytics; risk of loss |
| Refresh-ahead | Refresh popular entries before expiry | Hot keys with expensive rebuilds |

## Keys

`{service}:{entity}:{version}:{id}` e.g. `catalog:product:v3:12345`. Bump the version on schema change instead of
flushing. In Redis Cluster, `{user:42}:cart` and `{user:42}:prefs` share a slot (hash tag) for multi-key operations.

## Freshness and invalidation

| Data | Approach |
|------|----------|
| Rarely changing reference data | Long TTL (hours) + invalidate on change |
| Entities edited by users | Delete on write + TTL (minutes) as a safety net |
| Aggregates/counters | Short TTL or periodic recompute |
| Per-user data | Short TTL; key includes user ID |
| Data changed by other services | Invalidate from change events (CDC, domain events) |

Race to avoid: reader misses, reads old value from DB, writer updates DB and deletes key, reader writes the old value to
cache. Mitigations: short TTLs, delete again after a delay ("delayed double delete"), or versioned values (write only if
newer, via Lua compare).

## Stampede protection

| Technique | How |
|-----------|-----|
| Single-flight (per process) | One in-flight load per key per process; others wait for it |
| Distributed lock | `SET lock:key token NX PX 5000`; losers serve stale or wait briefly |
| Probabilistic early expiration (XFetch) | Refresh before expiry with probability rising as expiry nears: `now - delta * beta * ln(rand()) >= expiry` |
| Stale-while-revalidate | Store value with soft TTL; serve stale and refresh in the background |
| TTL jitter | Spread expiries of keys created together |

## Hot keys

- Detect: `redis-cli --hotkeys` (with LFU), client-side sampling, proxy metrics.
- Fix: in-process L1 cache with 1-5 s TTL (fleet absorbs reads), key copies (`key#1..key#8`, random read, write all),
  read replicas for that shard.

## Big keys

Values over ~100 KB, or collections with millions of elements, block Redis (single-threaded command execution) and
saturate the network. Split, compress, paginate collections, use `UNLINK` instead of `DEL`, scan with `SCAN`/`HSCAN`.

## Negative caching

Cache "not found" for a short TTL (e.g. 30-60 s) to stop repeated misses (and enumeration attacks) hitting the DB.

## Layers

| Layer | Latency | Scope | Notes |
|-------|---------|-------|-------|
| CDN | ms at edge | Public responses | Cache-Control, surrogate keys for purges |
| In-process (L1) | ns-us | One instance | Tiny TTL; invalidation broadcast optional |
| Redis (L2) | ~0.2-1 ms | Shared | Main cache |
| Database buffer cache | | | Not a substitute for app caching at high RPS |

## When Redis is down

Fail open with limits: serve from DB with a concurrency cap (semaphore) and shed excess load, rather than letting full
traffic hit the database.
