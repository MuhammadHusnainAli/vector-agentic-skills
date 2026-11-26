---
name: cache-aside-pattern-implementer
description: "Implement cache-aside correctly in application code (Python, Node.js/TypeScript, Go, Java, C#): a get-or-load helper with typed serialisation, versioned keys, TTL with jitter, delete-on-write invalidation after commit, single-flight to collapse concurrent misses, stale-while-revalidate with soft and hard TTLs, negative caching, batch loading with MGET, an optional in-process L1 layer, timeouts and circuit breaking so a slow or dead Redis doesn't slow requests, metrics per keyspace, and tests for races and stampedes. Reviews code for caching without TTLs, updating instead of deleting on writes, invalidating before commit, unbounded concurrent misses, unhandled Redis errors, pickled objects and keys missing tenant IDs. Use when adding caching to a service or fixing a cache implementation."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Cache-Aside Pattern Implementer

Cache-aside is three lines in a blog post and a source of subtle bugs in production. Writers update the cache before
the transaction commits and readers see data that was rolled back. A thousand requests miss at once and all query the
database. Redis has a slow minute and every request waits on it. One tenant's cached data is served to another because
the key had no tenant ID. This skill implements one well-tested `get_or_load` helper per service and uses it everywhere.

## Trigger Conditions

Activate this skill when the user:
- Adds caching to a repository, service or endpoint
- Has stale cache data, stampedes on misses or latency spikes from Redis
- Reviews caching code
- Needs batch caching for lists (MGET) or an in-process cache layer

Strategy and sizing: [redis-cache-strategy-designer](../redis-cache-strategy-designer/SKILL.md). Repository layer: [orm-repository-layer-writer](../orm-repository-layer-writer/SKILL.md).

## The Helper

```python
def get_or_load(key, loader, ttl, *, soft_ttl=None, negative_ttl=60):
    """Return cached value; on miss load once (single-flight), cache with jittered TTL; serve stale while refreshing."""
```
Every cached read in the service goes through it, so correctness, metrics and fallbacks live in one place
(implementations in references/implementations.md).

## Workflow

```
1. KEY       -> builder: f"{svc}:{entity}:v{schema}:{tenant}:{id}" (tenant always included for tenant data)
2. READ      -> get_or_load with loader, TTL, soft TTL for hot keys, negative TTL
3. BATCH     -> get_many: MGET known keys, load misses in one query, MSET with jittered TTLs
4. WRITE     -> commit first, then delete affected keys (on_commit hooks); or invalidate via events
5. FAILURE   -> Redis timeouts ~10-50 ms; on error go to the loader with a concurrency limit; circuit breaker
6. OBSERVE   -> hits, misses, stale serves, load time, errors per keyspace
7. TEST      -> races, stampede, Redis down, invalidation after commit (references/correctness-and-testing.md)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| CC001 | high | Cache invalidated or written before the DB transaction commits |
| CC002 | high | Tenant/user-scoped data cached under keys without the tenant/user ID |
| CC003 | high | Redis errors or timeouts fail the request instead of falling back |
| CC004 | medium | Entries without TTL |
| CC005 | medium | Writers update cached values instead of deleting (race leaves stale data) |
| CC006 | medium | No single-flight or stale serving for hot keys |
| CC007 | medium | Per-item GET in loops instead of MGET/pipelines |
| CC008 | low | Pickle/native serialisation (security, cross-language, version fragility) |

## Output

The helper for the stack, key builder, read and write integration points, batch functions, configuration (timeouts,
TTLs), metrics, tests, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [implementations.md](references/implementations.md) | get_or_load and get_many in Python, TypeScript, Go and Java with single-flight, jitter, SWR, negative caching |
| [correctness-and-testing.md](references/correctness-and-testing.md) | Write paths and commit hooks, race analysis, fallbacks, metrics, tests for races and failures |
