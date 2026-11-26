# Correctness and Testing

## Write path

```python
def update_product(product_id, changes):
    with db.transaction() as tx:
        repo.update(product_id, changes)
        tx.on_commit(lambda: cache.delete(product_key(product_id), list_keys_for(product_id)))
```
- Delete after commit. Deleting before commit lets a concurrent reader cache the old value from the not-yet-committed
  state; deleting inside the transaction then rolling back leaves the cache empty (harmless) but the pattern is fragile.
- For writes from other services, invalidate from events (outbox/CDC) with the entity ID.
- Lists and aggregates that contain the entity need invalidation too: use cache tags (a set of keys per tag) or short TTLs.

## The classic race (and mitigations)

```
T1 reader: miss -> read DB (old value) ............................ -> SET cache old value   (stale until TTL)
T2 writer:              update DB -> commit -> DELETE cache key
```
Mitigations: short TTL bounds staleness; delayed second delete (schedule another delete ~1 s after commit); versioned
values (store `version` and only `SET` if newer using a Lua script); or lease tokens (Memcached-style leases: a miss gets a
token, a delete invalidates outstanding tokens).

## Fallback when Redis fails

- Client timeouts of 10-50 ms; no retries on cache reads.
- Circuit breaker opens after repeated errors: skip Redis entirely for a cool-down.
- Bound concurrent loader calls with a semaphore so the database isn't flooded while the cache is down; excess requests
  get 503 + Retry-After (load shedding) rather than taking the database down.

## Metrics

Per keyspace (prefix): hits, misses, stale serves, negative hits, load latency, load errors, cache errors, value size.
Hit rate below expectations usually means wrong keys (high cardinality, missing normalisation) or TTL too short.

## Tests

| Test | Assert |
|------|--------|
| Miss then hit | Loader called once, second call served from cache |
| Stampede | 100 concurrent calls on a cold key -> loader called once per process |
| Negative caching | Missing entity cached as null; loader not called again within negative TTL |
| Invalidation after commit | Update in a transaction: key deleted only after commit; rollback leaves cache untouched |
| Redis down | Requests succeed via loader within latency budget; circuit opens |
| Tenant isolation | Same entity ID in two tenants -> two keys, no cross-tenant read |
| Serialisation | Round trip of every cached type; schema version bump changes the key |

Use a real Redis in integration tests (Testcontainers); fakes hide timeout and serialisation behaviour.
