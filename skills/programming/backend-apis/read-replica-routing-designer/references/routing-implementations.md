# Routing Implementations

## Django (database router)

```python
class PrimaryReplicaRouter:
    def db_for_read(self, model, **hints):
        if getattr(_local, "force_primary_until", 0) > time.time() or transaction.get_connection().in_atomic_block:
            return "default"
        return random.choice(["replica1", "replica2"])
    def db_for_write(self, model, **hints): return "default"
# middleware: after a request that wrote, set a cookie 'primary_until'; on later requests set _local.force_primary_until
```
Explicit: `Order.objects.using("default")` for correctness-critical reads.

## Rails (multiple databases)

```ruby
class ApplicationRecord < ActiveRecord::Base
  connects_to database: { writing: :primary, reading: :primary_replica }
end
# config: automatic role switching with a delay after writes
config.active_record.database_selector = { delay: 2.seconds }
config.active_record.database_resolver = ActiveRecord::Middleware::DatabaseSelector::Resolver
config.active_record.database_resolver_context = ActiveRecord::Middleware::DatabaseSelector::Resolver::Session
```

## SQLAlchemy

Two engines; a session factory per intent (`ReadSession`, `WriteSession`) used explicitly by repository methods, or a
custom `Session.get_bind()` that chooses the engine (primary when flushing or inside a write transaction).

## Spring

`AbstractRoutingDataSource` keyed by a thread-local/transaction attribute; `@Transactional(readOnly = true)` methods
route to replicas (wrap with `LazyConnectionDataSourceProxy` so the routing decision happens after the transaction's
read-only flag is set).

## Prisma

`@prisma/extension-read-replicas`: `prisma.$extends(readReplicas({ url: [r1, r2] }))`; reads go to replicas, writes and
transactions to the primary; `prisma.$primary()` for explicit primary reads.

## EF Core

Separate `DbContext` registrations (or connection strings) for read and write; query services that tolerate lag use the
read context with `AsNoTracking()`.

## Proxies

| Proxy | Notes |
|-------|-------|
| ProxySQL (MySQL) | Query rules route `SELECT` to reader hostgroups; `max_replication_lag` excludes lagging replicas; GTID tracking for causal reads |
| pgpool-II / Pgcat (PostgreSQL) | Load balancing of reads, lag-based exclusion; beware statement-based routing inside transactions |
| Cloud reader endpoints | DNS/LB over replicas; no read-your-writes guarantees |

Application-level routing is usually more correct than statement-based proxy routing because the app knows intent.

## Failover

- Promotion changes which node is primary: use cluster endpoints/DNS, drivers with multi-host failover
  (`target_session_attrs=read-write` in libpq), and short DNS TTLs.
- After failover, replicas re-sync; lag may spike: lag checks protect users.

## Alternatives

| Problem | Often better than more replicas |
|---------|--------------------------------|
| Same hot rows read repeatedly | Cache |
| Expensive aggregations | Materialised views / pre-computed read models |
| Write throughput limit | Sharding / partitioning, queueing writes |
| Global low-latency reads | Edge caches, regional read models |
