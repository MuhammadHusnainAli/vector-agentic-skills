# Fixtures and Dependency Overrides

## Layout

```
tests/
  conftest.py            # app client, db, users, tokens, anyio_backend
  factories.py           # build/create helpers for models
  unit/                  # no FastAPI: services, domain, validators
  api/                   # one file per router: test_items.py, test_orders.py
  integration/           # real Postgres/Redis, migrations, repositories
  contract/              # openapi snapshot, schemathesis
  snapshots/openapi.json
```

`pyproject.toml`:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-ra --strict-markers"
markers = ["integration: needs real services"]
filterwarnings = ["error::DeprecationWarning:app.*"]

[dependency-groups]
dev = ["pytest>=8", "anyio>=4", "httpx2>=2.18", "asgi-lifespan>=2", "pytest-cov>=6", "pytest-xdist>=3", "inline-snapshot"]
```

## Database: one transaction per test (SQLModel / SQLAlchemy sync)

```python
# tests/conftest.py
import pytest
from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

from app.api.deps import get_session
from app.main import app

TEST_DATABASE_URL = "postgresql+psycopg://app:app@localhost:5433/app_test"


@pytest.fixture(scope="session")
def engine():
    engine = create_engine(TEST_DATABASE_URL)
    SQLModel.metadata.create_all(engine)      # or: alembic upgrade head
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(engine):
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")  # app commits become savepoints
    yield session
    session.close()
    transaction.rollback()                     # undo everything the test did
    connection.close()


@pytest.fixture
def client(db_session):
    app.dependency_overrides[get_session] = lambda: db_session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
```

Async (SQLAlchemy 2 asyncio):

```python
@pytest.fixture
async def db_session(async_engine):
    async with async_engine.connect() as conn:
        trans = await conn.begin()
        session = AsyncSession(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False)
        yield session
        await session.close()
        await trans.rollback()
```

SQLite in-memory is fine for unit-ish API tests but hides Postgres behaviour (JSONB, constraints, locking,
`ON CONFLICT`). Run repository and migration tests against the real engine (testcontainers or a CI service).

## Factories

```python
# tests/factories.py
from itertools import count

_ids = count(1)


def make_item(**overrides) -> Item:
    data = {"name": f"item-{next(_ids)}", "price": 9.99, "owner_id": 1} | overrides
    return Item(**data)


def create_item(session, **overrides) -> Item:
    item = make_item(**overrides)
    session.add(item)
    session.flush()          # get the ID without committing the outer transaction
    return item
```

Use polyfactory (`ModelFactory[ItemCreate]`) when schemas are large; keep explicit overrides for the fields a test
asserts on.

## Auth

```python
@pytest.fixture
def user():
    return User(id=1, email="alice@example.com", scopes=["items:read", "items:write"])


@pytest.fixture
def client(db_session, user):
    app.dependency_overrides[get_session] = lambda: db_session
    app.dependency_overrides[get_current_user] = lambda: user
    ...


# Test the real dependency separately with real tokens
@pytest.fixture
def token_factory(rsa_key):
    def make(**claims):
        payload = {"sub": "1", "iss": settings.jwt_issuer, "aud": settings.jwt_audience, "exp": time.time() + 300} | claims
        return jwt.encode(payload, rsa_key, algorithm="RS256")
    return make


def test_expired_token_is_rejected(raw_client, token_factory):
    r = raw_client.get("/items/", headers={"Authorization": f"Bearer {token_factory(exp=time.time() - 1)}"})
    assert r.status_code == 401
```

## Outbound HTTP with `httpx2.MockTransport`

```python
from httpx2 import AsyncClient, MockTransport, Request, Response

from app.clients import get_payments_client


def payments_handler(request: Request) -> Response:
    if request.url.path == "/v1/charges":
        return Response(201, json={"id": "ch_1", "status": "succeeded"})
    return Response(404)


async def override_payments_client():
    async with AsyncClient(base_url="https://payments.test", transport=MockTransport(payments_handler)) as client:
        yield client


@pytest.fixture
def client_with_payments():
    app.dependency_overrides[get_payments_client] = override_payments_client   # lifespan dep: set before `with`
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
```

Test failure paths too: a handler that returns 503 or raises `httpx2.ConnectError` proves your retry and error
mapping.

## Lifespan dependencies

- `Depends(get_x, scope="lifespan")` is resolved once at startup. Override it **before** entering
  `with TestClient(app)`; a later override is ignored for the life of that client.
- Without `with`, requests to routes that use it fail with
  `DependencyScopeError: Lifespan dependency ... was not initialized`.
- Async tests: `async with LifespanManager(app) as manager:` then `ASGITransport(app=manager.app)`. `ASGITransport`
  alone never runs startup.
- Assert setup and cleanup ran once: count calls in the override across two requests inside one `with` block.

## Settings

```python
from app.core.config import Settings, get_settings


@pytest.fixture
def settings_override():
    app.dependency_overrides[get_settings] = lambda: Settings(feature_x_enabled=True, _env_file=None)
    yield
    app.dependency_overrides.pop(get_settings)
```

Construct `Settings(_env_file=None, ...)` so a developer's `.env` cannot leak into tests; set required values via
`monkeypatch.setenv` when the app reads settings at import time.

## Common failures

| Symptom | Cause | Fix |
|---------|-------|-----|
| `DependencyScopeError` | Lifespan dep without `with TestClient(app)` | Use the context manager / LifespanManager |
| Test passes alone, fails in suite | Override not cleared, module-level state | Fixture teardown `dependency_overrides.clear()` |
| `RuntimeError: Task attached to a different loop` | Async engine created at import, used across loops | Create engines in fixtures; `anyio_backend` session-scoped |
| 422 on JSON posts after upgrade | Missing `Content-Type: application/json` (0.132 strict check) | Use `json=`; or `FastAPI(strict_content_type=False)` for legacy clients |
| Data leaks between tests | App commits on its own connection | Bind the app session to the test connection with savepoints |
