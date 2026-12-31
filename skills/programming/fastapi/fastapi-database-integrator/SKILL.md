---
name: fastapi-database-integrator
description: "Connect FastAPI 0.170+ to SQL databases correctly: SQLModel (FastAPI's recommended layer) or SQLAlchemy 2.0, sync or async engines (psycopg 3, asyncpg, aiosqlite); the engine as a scope='lifespan' dependency disposed at shutdown; one session per request via a yield dependency with rollback and streaming-aware scope; commits, unit of work and repositories; Alembic instead of create_all; selectinload against N+1; expire_on_commit=False for async; pool sizing across instances, workers, pool_size, max_overflow and max_connections with Depends(max_concurrency=...) matched to the pool; PgBouncer, replicas and transactional tests. Ships a connection-budget calculator and an auditor for module-level sessions and engines, sync sessions in async routes, driver mismatches, sessions in background tasks and legacy query(). Use when adding a database to FastAPI, fixing pool exhaustion or too many connections, choosing sync vs async, or reviewing FastAPI data access."
metadata:
  category: programming
  subcategory: fastapi
  version: "1.0.0"
---

# FastAPI Database Integrator

The classic FastAPI database bugs are lifetime bugs. A module-level `Session` gets shared by every thread. A sync
`session.exec()` runs inside `async def` and freezes the event loop. Four replicas each run four workers, each with
`pool_size=20`, and that adds up to 320 connections against a 100-connection Postgres. An engine created at import time
never gets disposed and can't be swapped in tests. This skill wires the database through dependencies with explicit
lifetimes, sizes the pools against the real connection budget, and audits existing code for these failure modes.

## Trigger Conditions

Activate this skill when the user:
- Adds PostgreSQL, MySQL, SQL Server or SQLite to a FastAPI app (SQLModel or SQLAlchemy)
- Chooses between sync `def` routes with a sync engine and `async def` with an async engine
- Sees "too many connections", `QueuePool limit ... reached`, `MissingGreenlet`, "session is closed" or slow endpoints
  with many queries
- Sets up Alembic migrations, repositories, transactions or database tests

## Sync or Async

| Choose | When | Stack |
|--------|------|-------|
| Sync engine + `def` routes | Default for CRUD services; simplest; FastAPI runs `def` in a thread pool (40 threads by default) | `sqlmodel` / `sqlalchemy` + `psycopg[binary]` (psycopg 3) |
| Async engine + `async def` routes | Many concurrent slow queries, or the app is already async end to end (httpx2, Redis) | `sqlalchemy[asyncio]` + `asyncpg` or psycopg 3 async; `AsyncSession(expire_on_commit=False)` |

Never mix them in one call path. A sync session in `async def` blocks the loop. An async session in a `def` route
needs a running loop.

## Wiring (SQLModel, sync)

```python
# src/app/db.py
LifespanSettings = Annotated[Settings, Depends(get_settings, scope="lifespan")]

def get_engine(settings: LifespanSettings) -> Iterator[Engine]:
    engine = create_engine(settings.database_url, pool_size=settings.db_pool_size,
                           max_overflow=settings.db_max_overflow, pool_pre_ping=True, pool_recycle=1800)
    yield engine
    engine.dispose()

EngineDep = Annotated[Engine, Depends(get_engine, scope="lifespan")]

def get_session(engine: EngineDep) -> Iterator[Session]:
    with Session(engine) as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise

# One alias -> one shared limit; size it to pool_size + max_overflow per worker
SessionDep = Annotated[Session, Depends(get_session, max_concurrency=15)]
```

Commit in the repository or service that owns the write, then `refresh()` before returning generated values. Keep the
default `scope="request"` when a streaming response reads from the session, and use `scope="function"` when the
session is only needed before streaming starts. Async wiring, repositories and relationship loading are in
[sqlmodel-and-sqlalchemy.md](references/sqlmodel-and-sqlalchemy.md).

## Pool Budget

```
peak connections = max instances x workers per instance x (pool_size + max_overflow)
budget           = max_connections - reserved (superuser, migrations, admin) - other clients
```

- Plan for deploys: a rolling update runs old and new pods together, and autoscaling adds instances. Use the
  maximum.
- Set `Depends(get_session, max_concurrency=N)` with `N = pool_size + max_overflow - connections used outside
  requests`. Excess requests then queue in FastAPI without holding a thread, instead of timing out in
  `pool_timeout`.
- When the budget per worker drops below about 2, put PgBouncer/pgcat (transaction mode) in front. With asyncpg behind
  PgBouncer, disable prepared statement caching (`connect_args={"statement_cache_size": 0}`).
- Read replicas: a second engine and `ReadSessionDep` for read-only routes. Routing rules are in
  [read-replica-routing-designer](../../backend-apis/read-replica-routing-designer/SKILL.md). General pool theory is in
  [database-connection-pool-tuner](../../backend-apis/database-connection-pool-tuner/SKILL.md).

## Workflow

```
1. CHOOSE    -> sync vs async (table above); driver (psycopg 3 / asyncpg / aiosqlite)
2. WIRE      -> get_engine (lifespan, dispose) -> get_session (yield, rollback) -> SessionDep with max_concurrency
3. MODELS    -> table models in models.py; API schemas in schemas/ (XCreate/XPublic); never return secrets columns
4. ACCESS    -> repositories per aggregate; select() 2.0 style; selectinload for relationships; paginate with keyset
5. MIGRATE   -> Alembic (autogenerate, review, upgrade in CI/CD before the new code serves traffic)
6. SIZE      -> python scripts/pool_budget.py ... ; set pool_size/max_overflow/max_concurrency from it
7. AUDIT     -> python scripts/session_audit.py src/app ; fix high/medium
8. TEST      -> override get_engine with SQLite/StaticPool or a Postgres test container; transaction-per-test rollback
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FDB001 | high | Session created at module level |
| FDB002 | high | Sync session calls inside `async def` |
| FDB003 | high | Async engine with a sync driver URL, or the reverse |
| FDB004 | medium | Engine created at import time (not a lifespan dependency) |
| FDB005 | medium | Session passed to a background task |
| FDB006 | medium | `async_sessionmaker`/`AsyncSession` without `expire_on_commit=False` |
| FDB007 | low | `metadata.create_all()` at import time instead of migrations |
| FDB008 | low | Legacy `session.query()` API |
| POOL001 | high | Peak connections exceed the database budget (pool_budget.py) |

## Output

The `db.py` wiring, models and repository code, the Alembic setup, the pool settings with the calculator's numbers,
test fixtures, and audit findings with fixes.

## Scripts

```bash
# Connection budget: exit 1 when the peak exceeds the budget
python scripts/pool_budget.py --instances 4 --max-instances 8 --workers-per-instance 2 \
    --pool-size 10 --max-overflow 5 --db-max-connections 200 --reserved 10 --other-clients 20
python scripts/pool_budget.py --instances 3 --pool-size 5 --max-overflow 2 --db-max-connections 100 \
    --max-concurrency 10 --json

# Static audit of sessions, engines and drivers
python scripts/session_audit.py src/app
python scripts/session_audit.py src/app/db.py src/app/api --json
```

`scripts/pool_budget.py` reports peak and steady-state connections, the headroom, the maximum safe per-worker pool and
the matching `max_concurrency`. `scripts/session_audit.py` implements the FDB codes above.

## Additional Resources

| File | Content |
|------|---------|
| [sqlmodel-and-sqlalchemy.md](references/sqlmodel-and-sqlalchemy.md) | Sync and async wiring, models vs schemas, repositories, transactions, relationships and N+1, keyset pagination, PgBouncer, replicas |
| [migrations-and-testing.md](references/migrations-and-testing.md) | Alembic setup and deploy order, zero-downtime migrations, test databases, transaction rollback fixtures, overrides |

Related: [fastapi-dependency-injection-designer](../fastapi-dependency-injection-designer/SKILL.md),
[fastapi-project-scaffolder](../fastapi-project-scaffolder/SKILL.md),
[fastapi-performance-tuner](../fastapi-performance-tuner/SKILL.md),
[fastapi-testing-strategist](../fastapi-testing-strategist/SKILL.md),
[orm-repository-layer-writer](../../backend-apis/orm-repository-layer-writer/SKILL.md).
