---
name: database-connection-pool-tuner
description: "Size and tune database connection pools from first principles instead of guesswork: connection hold time, Little's law for busy connections, Erlang C for the chance and length of waits, per-instance pools vs fleet-wide totals at the autoscaling ceiling, database parallel capacity (cores x 2) versus max_connections, external poolers (PgBouncer transaction mode, RDS Proxy, ProxySQL, Odyssey) and their trade-offs (prepared statements, session state), pool settings (min/max, acquire timeout, idle and max lifetime, validation, leak detection) for HikariCP, SQLAlchemy, node-postgres/Prisma, Go database/sql, pgx and .NET, serverless connection storms, and monitoring pool wait time. Ships pool_size.py, which recommends the smallest pool that keeps waits rare and flags totals over the database limit, fleet-wide concurrency beyond database capacity, oversized pools and long-held connections. Use when tuning pools, fixing 'too many connections' or pool timeout errors, or planning database capacity for scaling out."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Database Connection Pool Tuner

Connection pool sizing is where "just add more pods" breaks. Every instance brings its own pool, so 40 pods × 20
connections is 800 connections to a database that runs about 64 queries in parallel. The extra connections don't add
throughput. They add memory, context switching and lock contention, until `too many connections` takes everything down.
The right pool is surprisingly small and follows from arithmetic: how long each request holds a connection, how many
requests arrive, and how much waiting is acceptable. `scripts/pool_size.py` does that arithmetic.

## Trigger Conditions

Activate this skill when the user:
- Sets or tunes pool sizes for an app, ORM or driver
- Sees "too many connections", "remaining connection slots are reserved", pool acquire timeouts or connection storms
- Scales out instances or adopts serverless with a relational database
- Evaluates PgBouncer, RDS Proxy or ProxySQL

Query-level performance lives in the SQL skills. Read scaling: [read-replica-routing-designer](../read-replica-routing-designer/SKILL.md). ORM usage:
[orm-repository-layer-writer](../orm-repository-layer-writer/SKILL.md).

## Workflow

```
1. MEASURE   -> requests/s per instance using the DB, queries per request, query time, time held in transactions
2. SIZE      -> python scripts/pool_size.py --rps R --instances N --max-instances M --queries-per-request Q --query-ms T --db-cores C
3. TOTAL     -> pools x max instances <= max_connections - reserved; else a pooler (references/pool-math-and-poolers.md)
4. DATABASE  -> fleet busy connections vs cores x 2; beyond that, reduce work (cache, replicas, faster queries)
5. SETTINGS  -> acquire timeout, max lifetime, idle timeout, validation, leak detection (references/driver-settings.md)
6. MONITOR   -> pool wait time, active/idle, timeouts; database connections and wait events
```

## Rules

| Rule | Why |
|------|-----|
| Small pools: roughly busy connections + headroom, not "max_connections / instances" | Extra connections queue inside the database instead of the app |
| Count at the autoscaling ceiling and during deploys (old + new pods) | Totals spike exactly when things are already stressed |
| Hold connections only for the query or transaction | Network calls inside transactions multiply pool needs |
| Acquire timeout shorter than the request timeout | Fail fast and shed load instead of piling up |
| Max lifetime below any proxy/LB/database idle cutoffs | Avoids broken connections after failover or NAT timeouts |
| Serverless and many small processes need a pooler or a data API | Thousands of short-lived clients overwhelm max_connections |

## Warnings (pool_size.py)

| Code | Meaning |
|------|---------|
| PS001 | Total connections at max scale exceed the database limit |
| PS002 | Fleet-wide busy connections exceed database parallel capacity |
| PS003 | Pool above the per-instance maximum |
| PS004 | Connections held over 100 ms per request |
| PS005 | Given pool makes too many requests wait |

## Scripts

```bash
python scripts/pool_size.py --rps 2000 --instances 20 --max-instances 40 --queries-per-request 3 --query-ms 2 --db-max-connections 500 --db-cores 32
python scripts/pool_size.py --rps 500 --instances 10 --query-ms 5 --pool 3      # evaluate an existing setting
```
Exit codes: 0 plan, 1 plan with warnings, 2 bad arguments.

## Output

Pool size per service, totals at scale, pooler recommendation and configuration, driver settings, monitoring and alerts.

## Additional Resources

| File | Content |
|------|---------|
| [pool-math-and-poolers.md](references/pool-math-and-poolers.md) | Little's law, Erlang C, database parallelism, PgBouncer/RDS Proxy/ProxySQL modes and caveats, serverless |
| [driver-settings.md](references/driver-settings.md) | HikariCP, SQLAlchemy, node-postgres, Prisma, Go database/sql and pgx, .NET settings; monitoring |
