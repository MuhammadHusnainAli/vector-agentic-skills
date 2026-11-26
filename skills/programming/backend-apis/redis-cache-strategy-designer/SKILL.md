---
name: redis-cache-strategy-designer
description: "Design caching with Redis (or Memcached) that cuts database load at high traffic without serving wrong data: what to cache and at which layer (in-process, Redis, CDN), patterns (cache-aside, read-through, write-through, write-behind, refresh-ahead), key design and versioning, TTLs with jitter, invalidation on writes (delete-on-write, events, tags), consistency trade-offs, stampede protection (single-flight, probabilistic early refresh, stale-while-revalidate), hot keys and big keys, negative caching, eviction policy (allkeys-lfu), Redis Cluster sharding and hash tags, pipelining, client-side caching and capacity planning. Ships cache_sizing.py, which estimates hit rate from a Zipf popularity model, database reads after the cache, memory with overhead and replicas, shard count, the hottest key's load and stampede size on expiry. Use when adding caching, sizing Redis, or fixing stale data, cache stampedes or hot keys."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Redis Cache Strategy Designer

A cache is how a database that handles 50k reads per second serves 800k. It's also where systems fail in new ways: a hot
key that melts one Redis shard, a popular entry expiring and sending 800 concurrent requests to the database, stale data
after a write, or a hit rate far lower than anyone assumed. Real access is skewed, so cache size and hit rate follow a
popularity curve, not a straight line. This skill designs the strategy and sizes it with `scripts/cache_sizing.py`.

## Trigger Conditions

Activate this skill when the user:
- Adds caching to reduce database or service load, or plans Redis capacity
- Has stale data, cache stampedes, hot keys, evictions or Redis CPU at 100%
- Chooses TTLs, invalidation strategy or cache layers
- Sizes a cache for a traffic target

Cache-aside code: [cache-aside-pattern-implementer](../cache-aside-pattern-implementer/SKILL.md). Read replicas as an alternative: [read-replica-routing-designer](../read-replica-routing-designer/SKILL.md).
API-level capacity: [rest-api-endpoint-designer](../rest-api-endpoint-designer/SKILL.md).

## Workflow

```
1. WHAT      -> read-heavy, expensive, tolerant of brief staleness; per item: freshness need (references/caching-strategies.md)
2. LAYERS    -> CDN (public) -> in-process L1 (hot, tiny TTL) -> Redis L2 -> database
3. SIZE      -> python scripts/cache_sizing.py --items N --cache-items K --reads R --value-bytes B --zipf s
4. KEYS      -> namespaced, versioned keys; hash tags for multi-key ops in Cluster
5. FRESHNESS -> TTL with jitter + invalidation on writes; staleness budget per data type
6. PROTECT   -> single-flight / early refresh for hot keys; negative caching; circuit breaker when Redis is down
7. OPERATE   -> eviction policy, memory, latency, hit rate per keyspace (references/redis-operations.md)
```

## Sizing Warnings (cache_sizing.py)

| Code | Meaning |
|------|---------|
| RC001 | Hottest key exceeds half a shard's ops |
| RC002 | Stampede: too many concurrent refills when a hot key expires |
| RC003 | Database reads after the cache exceed the limit |
| RC004 | Big values |
| RC005 | Estimated hit rate below target |

## Rules

| Rule | Why |
|------|-----|
| Every entry has a TTL, with jitter (+-10-20%) | Bounded staleness; no synchronized mass expiry |
| Invalidate (delete) on write, not update-in-place from the writer | Avoids races that leave stale values |
| Hot keys get an in-process L1 or replicated copies | One Redis shard can't serve unlimited reads of one key |
| Protect refills (single-flight / stale-while-revalidate) | Stampedes take down the database the cache protects |
| The service survives Redis being down (fallback with limits) | The cache is an optimisation, not the source of truth |
| Measure hit rate per keyspace | One global hit rate hides useless caches |

## Scripts

```bash
python scripts/cache_sizing.py --items 50000000 --cache-items 5000000 --reads 800000 --value-bytes 1200 [--zipf 1.0] [--writes 20000] [--fill-ms 20] [--json]
```
Use `--cache-gb` instead of `--cache-items` to derive capacity from memory. Tunables: key size, per-key overhead,
fragmentation, replicas, usable GB per node, ops per shard, DB read limit, target hit rate. Exit codes: 0 plan, 1 plan
with warnings, 2 bad arguments.

## Output

Caching plan per data type (layer, pattern, key, TTL, invalidation, staleness budget), sizing results, Redis topology
and configuration, protections, and monitoring.

## Additional Resources

| File | Content |
|------|---------|
| [caching-strategies.md](references/caching-strategies.md) | Patterns, TTLs and invalidation, consistency, stampedes, hot and big keys, negative caching, layers |
| [redis-operations.md](references/redis-operations.md) | Eviction, memory, Cluster and hash tags, pipelining, client-side caching, persistence, monitoring, incidents |
