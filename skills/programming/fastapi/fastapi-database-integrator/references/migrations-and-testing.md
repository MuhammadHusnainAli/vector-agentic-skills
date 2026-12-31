# Migrations and Database Testing

## Alembic setup

```bash
uv add alembic
uv run alembic init -t async migrations      # or plain `alembic init migrations` for sync engines
```

`migrations/env.py`:

```python
from sqlmodel import SQLModel
from app.core.config import get_settings
from app import models  # noqa: F401  (import every model so metadata is complete)

config.set_main_option("sqlalchemy.url", get_settings().database_url)
target_metadata = SQLModel.metadata
```

- `uv run alembic revision --autogenerate -m "add orders.status"`, then **read the generated file**. Autogenerate
  misses renames (it emits drop and add), server defaults and some constraint changes.
- Add `import sqlmodel` to `script.py.mako` so generated migrations can use `sqlmodel.sql.sqltypes.AutoString`.
- Remove `SQLModel.metadata.create_all()` from anything that runs outside local development and tests.

## Deploy order

1. Run `alembic upgrade head` as a separate step (a CI/CD job, a Kubernetes Job, or a Container Apps job) **before** the
   new code takes traffic. Don't run it in the app's startup, because several replicas would race.
2. Write migrations that work with both the old and the new code version (expand/contract):
   - Add a nullable column, deploy code that writes it, backfill in batches, then add `NOT NULL` in a later release.
   - Rename = add new column, dual-write, backfill, switch reads, drop the old column later.
   - On Postgres, use `CREATE INDEX CONCURRENTLY` (`op.create_index(..., postgresql_concurrently=True)` inside
     `with op.get_context().autocommit_block():`).
3. Keep a downgrade path for the last release, or a documented roll-forward fix.

## Test database options

| Option | Speed | Fidelity | Use for |
|--------|-------|----------|---------|
| SQLite in memory + `StaticPool` | Fastest | Low (no Postgres types, different locking) | Unit tests of routes and services |
| Postgres in Docker/Testcontainers | Seconds to start | High | Repositories, migrations, constraints, JSONB, concurrency |
| Shared test Postgres + transaction rollback per test | Fast after startup | High | Large suites |

### SQLite override (sync)

```python
from sqlalchemy.pool import StaticPool

def get_test_engine() -> Iterator[Engine]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()

@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_engine] = get_test_engine     # before TestClient: lifespan dependency
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
```

### Transaction rollback per test (Postgres)

```python
@pytest.fixture(scope="session")
def engine():
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    command.upgrade(alembic_config, "head")          # migrations are part of what you test
    yield engine
    engine.dispose()

@pytest.fixture
def session(engine) -> Iterator[Session]:
    connection = engine.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session                                    # app commits become SAVEPOINT releases
    session.close()
    outer.rollback()                                 # nothing persists between tests
    connection.close()

@pytest.fixture
def client(session) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
```

`join_transaction_mode="create_savepoint"` (SQLAlchemy 2.0) lets the code under test call `commit()` while the outer
transaction still rolls everything back.

## What to test at the database layer

- Unique and foreign-key violations map to 409/422, not 500.
- Pagination is stable: no duplicates or gaps across pages when rows are inserted between requests.
- Query count per endpoint stays flat as data grows (N+1 guard).
- Migrations apply on an empty database and on a copy of production's schema, and `alembic check` reports no drift.
- Concurrency limits: with `max_concurrency=N`, N+1 parallel requests all succeed and none hits a pool timeout.

More testing patterns: [fastapi-testing-strategist](../../fastapi-testing-strategist/SKILL.md).
