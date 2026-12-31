---
name: fastapi-testing-strategist
description: "Plan and write the test suite for a FastAPI 0.170+ service: sync tests with TestClient, async tests with httpx2 AsyncClient + ASGITransport under the anyio pytest plugin, dependency_overrides for auth, databases and outbound HTTP (httpx2 MockTransport), lifespan dependencies (overrides set before entering `with TestClient(app)`, LifespanManager for async clients), database fixtures that roll back per test, factories, OpenAPI contract snapshots and breaking-change diffs, Schemathesis property-based tests, SSE, JSON Lines and WebSocket tests, MCP tool tests, and CI coverage gates. Finds routes that no test calls. Use when adding tests to a FastAPI app, fixing flaky or slow FastAPI tests, testing auth, streaming, lifespan or MCP endpoints, or setting test and coverage gates in CI."
metadata:
  category: programming
  subcategory: fastapi
  version: "1.0.0"
---

# FastAPI Testing Strategist

Most FastAPI test suites fail in three ways. They test through real infrastructure, so they are slow and flaky.
They forget that lifespan dependencies only start inside `with TestClient(app)`, so tests fail with a
`DependencyScopeError`. Or they never call half the routes. Recent FastAPI releases changed observable behaviour too:
JSON bodies now need a JSON `Content-Type` (0.132), explicit `null` differs from an omitted field (0.151), and
unchecked form booleans no longer default to `False` (0.162). An upgrade without contract tests ships those changes
to clients unnoticed. This skill lays out a fast, layered suite: overrides instead of mocks deep in the code, real
database transactions rolled back per test, a snapshot of the OpenAPI contract, and a gate that finds untested routes.

## Trigger Conditions

Activate this skill when the user:
- Writes or reviews tests for FastAPI routes, dependencies, auth, streaming, WebSockets or MCP tools
- Asks about `TestClient`, `AsyncClient`, `ASGITransport`, `dependency_overrides`, pytest fixtures or anyio
- Has flaky, slow, order-dependent or event-loop-related test failures
- Upgrades FastAPI/Pydantic and wants proof that clients are not broken
- Wants coverage or untested-route gates in CI

## Test Pyramid for a FastAPI Service

| Layer | What | Tooling | Share |
|-------|------|---------|-------|
| Unit | Services, domain logic, validators (no FastAPI) | pytest | 50-60% |
| API | Routes through the ASGI app with overridden infrastructure | `TestClient` / `AsyncClient` + overrides | 30-40% |
| Integration | Real Postgres/Redis in containers, migrations, repositories | testcontainers or CI services, rollback fixtures | 5-10% |
| Contract | OpenAPI snapshot + breaking-change diff; Schemathesis fuzzing | `app.openapi()`, schemathesis | a few |
| Smoke / E2E | Deployed URL health, auth, one happy path | `httpx2`, k6, Postman | a few |

## Core Patterns

```python
# tests/conftest.py
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user, get_session
from app.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def client(db_session, user):
    app.dependency_overrides[get_session] = lambda: db_session
    app.dependency_overrides[get_current_user] = lambda: user
    with TestClient(app) as c:        # `with` runs startup/shutdown and lifespan dependencies
        yield c
    app.dependency_overrides.clear()
```

```python
# tests/api/test_items.py
def test_create_item_returns_201(client):
    response = client.post("/items/", json={"name": "Plumbus", "price": 3.5})
    assert response.status_code == 201
    assert response.json()["name"] == "Plumbus"


def test_create_item_rejects_negative_price(client):
    response = client.post("/items/", json={"name": "Plumbus", "price": -1})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "price"]
```

Async tests (when the test itself awaits async code):

```python
import pytest
from asgi_lifespan import LifespanManager
from httpx2 import ASGITransport, AsyncClient

from app.main import app

pytestmark = pytest.mark.anyio


async def test_read_items_async():
    async with LifespanManager(app) as manager:     # ASGITransport does not run the lifespan by itself
        async with AsyncClient(transport=ASGITransport(app=manager.app), base_url="http://test") as ac:
            response = await ac.get("/items/")
    assert response.status_code == 200
```

## Rules

1. **Override at the dependency boundary** (`app.dependency_overrides[get_x]`), not with `mock.patch` deep inside
   modules. Override the function that `Depends()` references; for a context-manager dependency override the
   factory itself.
2. **Lifespan dependencies**: set their overrides *before* `with TestClient(app)`; FastAPI resolves them at startup.
   Without `with`, they are not initialized (`DependencyScopeError`).
3. **Clear overrides** after each test (fixture teardown) to avoid order-dependent failures.
4. **One transaction per test, rolled back**, with the app's session bound to that connection. Never truncate a
   shared database between tests running in parallel.
5. **Outbound HTTP**: inject the client through a dependency and override it with `httpx2.MockTransport`. No real
   network in unit/API tests.
6. **Auth**: test the real auth dependency once (valid, expired, wrong audience, missing scope); override it with a
   fixed user everywhere else.
7. **Assert the contract**: status code, the fields clients rely on, and error shapes. Snapshot `app.openapi()` and
   diff it in CI ([rest-api-versioning-strategist](../../backend-apis/rest-api-versioning-strategist/SKILL.md) has
   `openapi_diff.py`).
8. **Test the unhappy paths that recent releases changed**: missing `Content-Type`, explicit `null`, omitted form
   booleans, oversize bodies (`max_body_size` -> 413).
9. **Every route has at least one test**: `python scripts/route_test_gap.py src/app tests` in CI.
10. Run with `pytest -n auto` (pytest-xdist) only when DB fixtures isolate per worker (separate schemas or databases).

## Workflow

```
1. INVENTORY  -> python scripts/route_test_gap.py src/app tests  (routes with no test)
2. FIXTURES   -> conftest: client, db_session (rollback), user/tokens, factories, MockTransport clients
3. API TESTS  -> happy path + validation + auth + not-found per route; streaming/WebSocket/MCP specifics
4. CONTRACT   -> openapi snapshot test; diff against main in CI; Schemathesis on staging
5. GATES      -> coverage >= 85% lines (branch for domain code), route gap 100% for public routes, no network
6. SPEED      -> no sleeps, no real network, session-scoped engine, function-scoped transactions, xdist
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FTS001 | high | Route with no test calling it (reported by the script) |
| FTS002 | high | Lifespan dependency override set after entering `TestClient`, or `TestClient(app)` used without `with` for an app with lifespan resources |
| FTS003 | medium | `dependency_overrides` set without teardown (order-dependent tests) |
| FTS004 | medium | Tests hit real external HTTP services or shared databases |
| FTS005 | medium | Only happy paths: no 401/403/404/422 assertions |
| FTS006 | medium | No OpenAPI contract snapshot or diff before upgrades |
| FTS007 | low | `time.sleep` / fixed waits in tests |

## Output

A test plan (layers, fixtures, gaps), conftest and test files, CI commands and gates, and the untested-route
report.

## Scripts

```bash
# Routes (method + path, router prefixes resolved) that no test calls; exit 1 below --min coverage
python scripts/route_test_gap.py src/app tests
python scripts/route_test_gap.py src/app tests --min 100 --json
```

`scripts/route_test_gap.py` reads decorators such as `@router.get("/{item_id}")`, `APIRouter(prefix=...)` and
`app.include_router(router, prefix=...)`, then matches test calls like `client.get("/items/42")` or
`ac.post(f"/items/{item.id}")` against path templates.

## Additional Resources

| File | Content |
|------|---------|
| [fixtures-and-overrides.md](references/fixtures-and-overrides.md) | conftest layout, DB rollback fixtures (sync and async), factories, auth, MockTransport, lifespan, settings overrides |
| [contract-streaming-and-ci.md](references/contract-streaming-and-ci.md) | OpenAPI snapshots, Schemathesis, SSE/JSONL/WebSocket/MCP tests, behaviour changes to cover on upgrade, CI gates |
