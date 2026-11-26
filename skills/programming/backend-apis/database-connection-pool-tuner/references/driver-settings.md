# Driver Settings

## HikariCP (Java)

```properties
maximumPoolSize=19              # from pool_size.py
minimumIdle=19                  # fixed-size pool (Hikari's recommendation)
connectionTimeout=2000          # ms to acquire; shorter than the request timeout
maxLifetime=1740000             # 29 min; below DB/proxy idle limits; Hikari adds jitter
idleTimeout=600000
keepaliveTime=300000
leakDetectionThreshold=10000    # log connections held > 10 s
```

## SQLAlchemy (Python)

```python
engine = create_engine(url, pool_size=10, max_overflow=5, pool_timeout=2, pool_recycle=1800, pool_pre_ping=True)
```
- One engine per process (gunicorn workers each have a pool: total = workers x pods x (pool_size + max_overflow)).
- Async: `create_async_engine` with asyncpg; same parameters.
- With PgBouncer transaction mode + asyncpg: `connect_args={"statement_cache_size": 0}` unless PgBouncer supports prepared statements.

## node-postgres / Prisma (Node.js)

```js
const pool = new Pool({ max: 10, idleTimeoutMillis: 30000, connectionTimeoutMillis: 2000, maxLifetimeSeconds: 1800 });
```
Prisma: `?connection_limit=10&pool_timeout=2` in the URL (default limit is `num_cpus * 2 + 1`); with PgBouncer add
`pgbouncer=true`.

## Go

```go
db.SetMaxOpenConns(10)
db.SetMaxIdleConns(10)
db.SetConnMaxLifetime(30 * time.Minute)
db.SetConnMaxIdleTime(5 * time.Minute)
```
pgxpool: `pool_max_conns=10 pool_min_conns=2 pool_max_conn_lifetime=30m pool_health_check_period=1m` in the DSN.

## .NET (Npgsql / SqlClient)

`Maximum Pool Size=10;Minimum Pool Size=2;Timeout=2;Connection Idle Lifetime=300;Connection Lifetime=1800` (Npgsql).
Pools are per connection string: identical strings share one pool.

## Monitoring

| Metric | Alert |
|--------|-------|
| Pool acquire wait time (p99) | Rising: pool too small or DB slow |
| Pool timeouts | Any sustained rate |
| Active vs max | Constantly at max |
| DB: total connections, `pg_stat_activity` states (idle in transaction!) | Near max_connections; long idle-in-transaction |
| DB wait events / active sessions | Above core count for long periods |

`idle in transaction` sessions hold locks and pool slots: set `idle_in_transaction_session_timeout` (PostgreSQL) and fix
the code that leaves transactions open.
