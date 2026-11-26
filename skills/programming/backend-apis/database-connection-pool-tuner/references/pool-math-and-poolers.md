# Pool Math and Poolers

## Little's law

Busy connections = arrival rate x hold time. 2,000 requests/s x 6 ms = 12 connections busy on average per instance.

## Erlang C (waiting for a connection)

With c connections and offered load a (busy connections on average), the probability a request waits is Erlang C(c, a),
and the mean wait is `C(c, a) x hold_time / (c - a)`. Waits fall off quickly once c is a few above a: for a = 12,
c = 19 gives about 4% waiting with sub-millisecond mean waits. `pool_size.py` finds the smallest c under your threshold.

## Database parallelism

A database executes roughly as many queries in parallel as it has cores (more for I/O-bound work). A common starting
point (HikariCP's guidance for PostgreSQL) is `connections = cores x 2 + effective disk spindles`. Beyond that, extra
active connections queue inside the database with worse latency than queueing in the app pool, and each PostgreSQL
connection is a process with its own memory.

## Poolers

| Pooler | Mode | Caveats |
|--------|------|---------|
| PgBouncer transaction mode | Server connection per transaction; thousands of clients over tens of server connections | Session state doesn't persist (SET, advisory session locks, LISTEN, temp tables); prepared statements need PgBouncer 1.21+ `max_prepared_statements` |
| PgBouncer session mode | Server connection per client session | Little multiplexing; mainly connection reuse |
| RDS Proxy / Cloud SQL Auth Proxy (pooling) / Azure PgBouncer | Managed pooling | Pinning: some session features pin a client to a connection and reduce multiplexing |
| ProxySQL (MySQL) | Multiplexing, query routing, read/write split | Config complexity |
| Supavisor / Odyssey | PostgreSQL poolers for many tenants | |

With a transaction-mode pooler: app pools can be larger (they're cheap client connections), the pooler's server pool is
sized to database parallelism (`default_pool_size` around cores x 2), and `max_client_conn` covers every app connection
at max scale.

## Serverless

- Lambda/Cloud Functions scale to thousands of concurrent instances, each with its own connection: use RDS Proxy /
  PgBouncer, HTTP data APIs (Neon serverless driver, PlanetScale, Aurora Data API) or cap concurrency.
- Create the client outside the handler to reuse connections across invocations; keep pool size 1 per instance.

## Deploys and failover

- Rolling deploys briefly run old and new pods: total connections = (instances + surge) x pool.
- After failover, every pool reconnects at once: jittered reconnects, max lifetime with jitter, connection timeouts.
