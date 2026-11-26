# Fixes by Leverage

| Rank | Fix | Examples | Typical effect |
|------|-----|----------|----------------|
| 1 | Remove work | Drop unused queries/fields, fix N+1, avoid repeated serialisation | Often 2-10x on the hot path |
| 2 | Cache | Cache-aside for hot reads, HTTP caching/CDN, memoise expensive computations | Removes load from the bottleneck in proportion to hit rate |
| 3 | Batch | Bulk inserts, DataLoader, batched API calls | Fewer round trips |
| 4 | Make it async | Queue non-critical work (emails, analytics) | Shorter request path |
| 5 | Improve the resource | Indexes, query rewrites, faster serialisation, connection reuse | Lower service time |
| 6 | Parallelise | Concurrent independent calls | Lower latency, same total work |
| 7 | Partition | Shard data, split hot keys, separate workloads (read replicas) | Removes contention |
| 8 | Scale out/up | More instances, bigger DB | Linear at best; costs money |

## By bottleneck type

| Bottleneck | Fixes |
|------------|-------|
| Database CPU | Indexes, query plans, caching, read replicas, fewer queries per request |
| Lock contention | Shorter transactions, row-level locking, avoid hot rows (counters), optimistic concurrency |
| Connection pool waits | Shorter queries/transactions first; then pool size within DB limits; PgBouncer/RDS Proxy |
| App CPU | Profile (flame graphs), cheaper serialisation, avoid regex/reflection on hot paths |
| GC pauses | Reduce allocation, tune heap/collector |
| Downstream API limits | Caching, batching, request coalescing, quotas negotiation, async |
| Queue lag | More consumers up to partition count, faster handlers, batch processing |

## Interpreting queue_model.py

- The bottleneck is the stage with the lowest `servers / (service x visits)` capacity; fixing anything else doesn't
  raise max throughput.
- Keep steady-state utilisation below ~70-80% for latency-sensitive stages; the load sweep shows why.
- High service-time variability (`--cv-service` > 1, e.g. mixed small and huge requests) inflates waiting: split
  workloads into separate pools.
- Validate the model against a measured point (utilisation and latency) before trusting projections.

## Sources

Brendan Gregg, "The USE Method" and *Systems Performance*; Tom Wilkie, RED method; Neil Gunther, *Guerrilla Capacity
Planning* (USL); Gil Tene, "How NOT to Measure Latency" (coordinated omission); Mor Harchol-Balter, *Performance Modeling
and Design of Computer Systems*.
