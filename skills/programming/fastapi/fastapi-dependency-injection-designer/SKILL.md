---
name: fastapi-dependency-injection-designer
description: "Design FastAPI dependency injection on FastAPI 0.170+: reusable Annotated aliases (SessionDep, CurrentUserDep), yield dependencies and their scopes (request, function, lifespan), lifespan dependencies that replace app.state and the deprecated on_event hooks, @contextmanager and @asynccontextmanager dependencies, Depends(max_concurrency=...) to protect connection pools (one alias = one shared limit), class dependencies via factory functions, Security() with OAuth2 scopes, router- and app-level dependencies, dependency_overrides for tests, and background-task and streaming lifetimes. Ships a static analyzer that prints each route's dependency tree and flags lifespan-to-request edges, swallowed exceptions in yield dependencies, blocking calls in async dependencies, split concurrency limits, request-scoped resources handed to background tasks, app.state and on_event. Use when structuring FastAPI dependencies, sharing clients or pools across requests, debugging dependency cleanup, or reviewing Depends usage."
metadata:
  category: programming
  subcategory: fastapi
  version: "1.0.0"
---

# FastAPI Dependency Injection Designer

Dependencies are how a FastAPI app acquires and releases everything it touches: settings, database sessions, HTTP
clients, the current user, rate-limit slots. Since late 2026 they also cover the whole application lifetime.
`Depends(..., scope="lifespan")` replaces `app.state` and startup hooks, and `max_concurrency` caps how many requests
can hold a pooled resource at once. Getting the scope wrong produces bugs that only show under load: sessions closed
before a stream finishes, exceptions swallowed by a `yield` dependency, a background task writing through a closed
session. This skill designs the dependency graph deliberately and checks an existing one statically.

## Trigger Conditions

Activate this skill when the user:
- Shares a DB engine, HTTP client, ML model or cache across requests, or still uses `app.state` / `@app.on_event`
- Writes `yield` dependencies, needs cleanup or rollback, or sees "session is closed" or connection-pool exhaustion
- Wants to limit concurrent use of a resource (pool size, GPU, third-party quota)
- Organises auth, tenancy or pagination as dependencies, or overrides dependencies in tests

## Scope Rules

| Scope | Runs | Cleanup | Use for |
|-------|------|---------|---------|
| `"lifespan"` | Once per worker at startup | At shutdown | Engines/pools, HTTP clients, loaded models, settings used by them |
| `"request"` (default) | Per request (cached within it) | After the response is sent | DB sessions, anything a streaming response reads |
| `"function"` | Per request | Right after the path function returns, before the response | Resources used only before streaming starts (auth lookups) |

- A lifespan dependency may only depend on other lifespan dependencies. Otherwise FastAPI raises
  `DependencyScopeError`.
- Lifespan dependencies used by any included route start with the app. Mounted sub-apps have their own lifespan, and
  starting the main app does not run it.
- Register startup work that nothing consumes with `FastAPI(dependencies=[Depends(init, scope="lifespan")])`.
- Each worker process gets its own lifespan values and its own `max_concurrency` counters.

## Core Patterns

```python
from typing import Annotated
from fastapi import Depends
from httpx2 import AsyncClient
from sqlmodel import Session

# Lifespan: one client per worker, closed at shutdown
async def get_http() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(base_url="https://api.partner.com", timeout=10) as client:
        yield client

HttpDep = Annotated[AsyncClient, Depends(get_http, scope="lifespan")]

# Request: one session per request, limited to the pool size; same alias everywhere = one shared limit
def get_session(engine: EngineDep) -> Iterator[Session]:
    with Session(engine) as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise                      # always re-raise, or handlers never see the error

SessionDep = Annotated[Session, Depends(get_session, max_concurrency=10)]

# Class dependency through a factory (explicit inputs, overridable)
def get_order_repo(session: SessionDep) -> OrderRepository:
    return OrderRepository(session)

OrderRepoDep = Annotated[OrderRepository, Depends(get_order_repo)]

# Run for side effects only (auth on a whole router)
router = APIRouter(prefix="/admin", dependencies=[AdminUserDep])
```

- `@contextlib.contextmanager` / `@asynccontextmanager` functions work directly in `Depends()` (0.168+), so one
  `get_session` can serve FastAPI routes and `with get_session(engine) as s:` in scripts.
- `max_concurrency` waits without occupying a worker thread. A `yield` dependency holds its slot until cleanup, which
  for `scope="request"` means until the response is sent. Put the limit on the dependency that creates the
  resource. Never acquire the same limited resource twice in one request (`use_cache=False`), because that
  deadlocks.
- Use `def` dependencies for blocking work (they run in the thread pool) and `async def` only when every call inside
  is awaited.

## Workflow

```
1. INVENTORY -> resources (pools, clients, models), per-request values (session, user, tenant), side-effect checks
2. SCOPE     -> lifespan vs request vs function per resource (table above); streaming routes keep request scope
3. ALIASES   -> one Annotated alias per dependency in api/deps.py or next to the resource (db.py)
4. LIMITS    -> max_concurrency on pool-backed dependencies = pool capacity per worker (see fastapi-database-integrator)
5. REPLACE   -> app.state / on_event / module globals -> lifespan dependencies
6. CHECK     -> python scripts/dep_graph.py src/app ; fix high/medium findings
7. TEST      -> app.dependency_overrides[...] set BEFORE `with TestClient(app)` so lifespan deps use the override
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FDI001 | high | Lifespan dependency depends on a non-lifespan dependency |
| FDI002 | high | `yield` dependency swallows exceptions (no re-raise) |
| FDI003 | high | Blocking call in an `async def` route or dependency |
| FDI004 | medium | `max_concurrency` repeated in several `Depends()` calls (separate limits) |
| FDI005 | medium | Request-scoped `yield` value passed to a background task |
| FDI006 | medium | `app.state` / `request.app.state` in routes or dependencies |
| FDI007 | medium | `@app.on_event` (deprecated) |
| FDI008 | low | `Depends()` as a default instead of an `Annotated` alias |
| FDI009 | low | `Depends(SomeClass)` instead of a factory function |

## Output

The dependency map (resource, scope, alias, limit, consumers), the code for `deps.py`/`db.py`, the migration steps from
`app.state`/`on_event`, test overrides, and analyzer findings with fixes.

## Scripts

`scripts/dep_graph.py` resolves `Depends`/`Security` in defaults, `Annotated` metadata and module-level aliases across
all scanned files, prints every route's dependency tree with scope, `yield`, `async` and limit flags, and reports the
review codes above.

```bash
python scripts/dep_graph.py src/app                  # tree + findings
python scripts/dep_graph.py src/app --no-graph       # CI gate (exit 1 on high/medium)
python scripts/dep_graph.py src/app/main.py --json
```

## Additional Resources

| File | Content |
|------|---------|
| [scopes-and-lifespan.md](references/scopes-and-lifespan.md) | Lifespan dependencies, migrating app.state/on_event/lifespan handlers, scopes with streaming and background tasks, concurrency limits and deadlocks |
| [patterns-and-testing.md](references/patterns-and-testing.md) | Auth and Security scopes, tenancy, pagination, caching, context-manager dependencies, overrides and lifespan tests |

Related: [fastapi-database-integrator](../fastapi-database-integrator/SKILL.md),
[fastapi-security-hardener](../fastapi-security-hardener/SKILL.md),
[fastapi-testing-strategist](../fastapi-testing-strategist/SKILL.md),
[fastapi-code-enhancer](../fastapi-code-enhancer/SKILL.md),
[fastapi-mcp-server-builder](../fastapi-mcp-server-builder/SKILL.md) (MCP tools use FastMCP's own `Depends`),
[python-asyncio-pattern-advisor](../../python/python-asyncio-pattern-advisor/SKILL.md).
