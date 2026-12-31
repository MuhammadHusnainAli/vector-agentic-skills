# Scopes, Lifespan Dependencies and Concurrency Limits

## Lifespan dependencies (FastAPI 0.166+)

```python
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, FastAPI
from httpx2 import AsyncClient


def partner_base_url() -> str:
    return "https://api.partner.com"


async def partner_client(
    base_url: Annotated[str, Depends(partner_base_url, scope="lifespan")],
) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(base_url=base_url, timeout=10) as client:
        yield client                     # created at startup, closed at shutdown


PartnerDep = Annotated[AsyncClient, Depends(partner_client, scope="lifespan")]

app = FastAPI()


@app.get("/quotes/{symbol}")
async def get_quote(symbol: str, partner: PartnerDep) -> dict:
    response = await partner.get(f"/quotes/{symbol}")
    response.raise_for_status()
    return response.json()
```

- The function runs once per worker process at startup. With four workers you get four clients.
- Inputs of a lifespan dependency must themselves be `scope="lifespan"`.
- Startup work without a consumer: `FastAPI(dependencies=[Depends(run_migrations_check, scope="lifespan")])`.
- Libraries that ship their own lifespan handler can still be passed to `FastAPI(lifespan=...)`. FastAPI combines it
  with lifespan dependencies. If you pass `lifespan=`, the deprecated `on_event` handlers are skipped.

## Migrating old startup code

| Before | After |
|--------|-------|
| `@app.on_event("startup")` creates `app.state.pool`; `@app.on_event("shutdown")` closes it | One `yield` dependency with `scope="lifespan"`: setup before `yield`, cleanup after |
| `async def lifespan(app): app.state.model = load(); yield` | `def get_model(): return load()` + `ModelDep = Annotated[Model, Depends(get_model, scope="lifespan")]` |
| `request.app.state.client` inside a route | `client: PartnerDep` parameter |
| Module-level `engine = create_engine(...)` | `get_engine()` lifespan dependency (testable, disposed at shutdown) |

Before deleting `app.state`, check whether middleware or mounted apps read it. Middleware cannot receive dependencies,
so either keep a narrow `app.state` entry for that middleware or move the logic into a dependency.

## Request vs function scope

```python
SessionDep = Annotated[Session, Depends(get_session)]                     # request: closes after the response
AuthSessionDep = Annotated[Session, Depends(get_session, scope="function")]  # closes before the response


@app.get("/export", response_class=EventSourceResponse)
async def export(session: SessionDep) -> AsyncIterable[Row]:
    for row in session.exec(select(Row)):     # needs the session while streaming -> request scope
        yield row


def require_member(user: CurrentUserDep, session: AuthSessionDep) -> None:
    if not session.get(Membership, user.id):  # only needed before the stream starts -> function scope
        raise HTTPException(403)
```

- Default `scope="request"` keeps a session open while a `StreamingResponse`, SSE or JSON Lines stream reads from it
  (0.118+ behaviour).
- `scope="function"` releases the connection early for long responses that don't need it.

## Exceptions in yield dependencies

```python
def get_session(engine: EngineDep) -> Iterator[Session]:
    with Session(engine) as session:
        try:
            yield session
            session.commit()          # optional "unit of work" style commit
        except Exception:
            session.rollback()
            raise                     # without this the error is swallowed (0.110+ semantics)
```

You may raise `HTTPException` or a domain exception after `yield` to translate errors. Cleanup that runs after the
response has started cannot change the response anymore.

## Background tasks

Treat background tasks as independent units with their own resources. Pass IDs, not sessions or ORM objects:

```python
def send_receipt(order_id: int) -> None:
    with Session(engine_for_tasks()) as session:      # new session inside the task
        order = session.get(Order, order_id)
        ...

@router.post("", status_code=201)
def create_order(payload: OrderCreate, session: SessionDep, tasks: BackgroundTasks) -> OrderPublic:
    order = repo_create(session, payload)             # committed
    tasks.add_task(send_receipt, order.id)
    return order
```

Anything that must survive a crash or a deploy belongs in a durable queue
([background-job-queue-designer](../../../backend-apis/background-job-queue-designer/SKILL.md)), not in `BackgroundTasks`.

## Concurrency limits (0.163+)

```python
SessionDep = Annotated[Session, Depends(get_session, max_concurrency=10)]
```

- Extra callers wait without blocking a thread. The slot is held until the dependency finishes, or until its cleanup
  finishes for `yield` dependencies.
- One `Depends()` object means one limit. Reuse the alias. Writing `Depends(get_session, max_concurrency=10)` in two
  routes creates two independent limits of 10 each.
- Limits are per worker process and per event loop. Size them from the pool: `max_concurrency <= pool_size +
  max_overflow` of that worker's engine, minus connections used outside requests.
- Sub-dependencies run before the limit applies, so put the limit on the dependency that actually creates the resource.
- Deadlock traps: one request that needs the same limited resource twice (`use_cache=False`), or two resources acquired
  in different orders by different requests. Acquire in a fixed order. Never nest the same limited dependency.
- A cached value reused within a request doesn't count twice.

Pool arithmetic: [pool_budget.py](../../fastapi-database-integrator/scripts/pool_budget.py).
