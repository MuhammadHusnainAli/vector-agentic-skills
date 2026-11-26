# Redis Operations

## Configuration for a cache

```
maxmemory <about 75% of node RAM>
maxmemory-policy allkeys-lfu      # evict least frequently used across all keys (cache workloads)
lazyfree-lazy-eviction yes
appendonly no                      # pure cache: no persistence needed (faster restarts with empty cache are acceptable)
save ""                            # or keep RDB snapshots if warm restarts matter
```
Use `volatile-*` policies only when the instance mixes cache keys (with TTL) and keys that must never be evicted
(better: separate instances).

## Memory

- Per-key overhead about 50-90 bytes plus value encoding; small hashes/sets use compact encodings (listpack) under size
  thresholds: grouping small fields in hashes can save memory.
- Watch `used_memory`, `mem_fragmentation_ratio`, `evicted_keys`; enable `activedefrag` if fragmentation grows.

## Scaling

| Need | Approach |
|------|----------|
| More memory or write throughput | Redis Cluster (16384 hash slots over shards) |
| More reads of the same keys | Replicas with `READONLY` reads (eventually consistent) |
| One hot key | L1 cache or key copies (Cluster can't split one key) |

Clients must be cluster-aware (MOVED/ASK redirects) and keep connection pools per node.

## Performance

- Pipelining / `MGET` batch round trips (a 100-key page in one round trip instead of 100).
- Avoid `KEYS`, large `SMEMBERS`/`HGETALL` on big collections, long Lua scripts.
- Client-side caching (RESP3 `CLIENT TRACKING`) lets clients keep L1 copies invalidated by Redis.
- Redis 6+ I/O threads help network-bound workloads; command execution stays single-threaded per shard. Valkey/KeyDB/
  Dragonfly are alternatives with different threading models.

## Monitoring

| Metric | Watch for |
|--------|-----------|
| Hit rate per keyspace (app-side metrics) | Useless caches, regressions |
| `instantaneous_ops_per_sec`, CPU | Shards near limits |
| Latency (`LATENCY DOCTOR`, slowlog) | Big keys, slow commands |
| `evicted_keys`, memory | Undersized cache |
| Connected clients, rejected connections | Pool leaks |
| Replication lag | Stale reads from replicas |

## Incidents

| Symptom | Cause | Fix |
|---------|-------|-----|
| One shard at 100% CPU | Hot key | L1 cache / key copies |
| Latency spikes | Big key operations, `KEYS`, fork for RDB | Split keys, SCAN, adjust persistence |
| DB overloaded after deploy or restart | Cold cache / stampede | Warmup, single-flight, gradual rollout |
| Stale data | Missing invalidation or race | Delete-on-write + short TTL + versioning |
