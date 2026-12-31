# Upgrade Recipes (to FastAPI 0.170 / Pydantic 2.14)

## Parameters and dependencies

```python
# Before
@app.get("/items")
def read_items(q: str = Query(None, max_length=50, regex="^[a-z]+$"),
               limit: int = Query(20, ge=1, le=100),
               token: str = Header(None, alias="X-Token"),
               db: Session = Depends(get_db)):
    ...

# After
DBDep = Annotated[Session, Depends(get_db)]

@app.get("/items")
def read_items(db: DBDep,
               q: Annotated[str | None, Query(max_length=50, pattern="^[a-z]+$")] = None,
               limit: Annotated[int, Query(ge=1, le=100)] = 20,
               token: Annotated[str | None, Header(alias="X-Token")] = None) -> list[ItemPublic]:
    ...
```

If a required parameter now follows defaulted ones, reorder the parameters. Check that no Python code calls the function
positionally. Repeated `limit`/`offset` pairs become one `Annotated[Pagination, Query()]` model with the same names,
defaults and constraints.

## Pydantic 1 to 2

| Pydantic 1 | Pydantic 2 |
|------------|------------|
| `class Config: orm_mode = True` | `model_config = ConfigDict(from_attributes=True)` |
| `class Config: allow_population_by_field_name = True` | `ConfigDict(populate_by_name=True)` |
| `class Config: schema_extra = {...}` | `ConfigDict(json_schema_extra={...})` |
| `name: str = ...` / `Field(..., gt=0)` | `name: str` / `Field(gt=0)` |
| `x: Optional[int]` (implicitly optional) | `x: int \| None = None` (without `= None` it's required) |
| `.dict()`, `.json()`, `.copy(update=...)` | `.model_dump()`, `.model_dump_json()`, `.model_copy(update=...)` |
| `Model.parse_obj(d)`, `Model.from_orm(o)`, `parse_raw(s)` | `Model.model_validate(d)`, `model_validate(o)`, `model_validate_json(s)` |
| `@validator("x")` | `@field_validator("x")` + `@classmethod` |
| `@root_validator(pre=True)` | `@model_validator(mode="before")` |
| `__root__: list[int]` | Declare `list[int]` directly (FastAPI uses a `TypeAdapter`) or `RootModel[list[int]]` |
| `from pydantic import BaseSettings` | `from pydantic_settings import BaseSettings, SettingsConfigDict` |

The `Optional` change matters most. In Pydantic 1, `x: Optional[int]` defaulted to `None`. In Pydantic 2 it's required
but nullable. Add `= None` wherever clients may omit the field.

## Startup, shutdown and shared state

```python
# Before
@app.on_event("startup")
async def startup():
    app.state.http = httpx.AsyncClient()

@app.on_event("shutdown")
async def shutdown():
    await app.state.http.aclose()

@app.get("/x")
async def x(request: Request):
    return (await request.app.state.http.get("https://example.com")).json()

# After
async def get_http() -> AsyncIterator[httpx2.AsyncClient]:
    async with httpx2.AsyncClient(timeout=10) as client:
        yield client

HttpDep = Annotated[httpx2.AsyncClient, Depends(get_http, scope="lifespan")]

@app.get("/x")
async def x(http: HttpDep) -> dict:
    return (await http.get("https://example.com")).json()
```

Tests: `app.dependency_overrides[get_http] = fake_http`, set before `with TestClient(app)`.

## Authentication libraries

```python
# python-jose -> PyJWT
import jwt
try:
    claims = jwt.decode(token, key, algorithms=["RS256"], audience=AUD, issuer=ISS)
except jwt.InvalidTokenError:             # was jose.JWTError
    raise credentials_error

# passlib -> pwdlib (keep old bcrypt hashes verifiable)
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from pwdlib.hashers.bcrypt import BcryptHasher

password_hash = PasswordHash((Argon2Hasher(), BcryptHasher()))   # first hasher is used for new hashes

valid, new_hash = password_hash.verify_and_update(password, user.password_hash)
if valid and new_hash:
    user.password_hash = new_hash          # transparently rehash bcrypt -> argon2 on login
```

Test a token issued by the old code, an expired token, a stored bcrypt hash and a new Argon2 hash. Remove `python-jose`
and `passlib` only once nothing imports them.

## Responses and streaming

```python
# Before
@app.get("/items/{id}", response_class=ORJSONResponse)
def get_item(id: int):
    return ORJSONResponse(jsonable_encoder(repo.get(id)))

# After
@app.get("/items/{id}")
def get_item(id: int) -> ItemPublic:
    return repo.get(id)
```

```python
# Before: hand-framed SSE
async def gen():
    async for e in events():
        yield f"event: update\ndata: {json.dumps(e)}\n\n"
return StreamingResponse(gen(), media_type="text/event-stream")

# After
from fastapi.sse import EventSourceResponse, ServerSentEvent

@app.get("/updates", response_class=EventSourceResponse)
async def updates() -> AsyncIterable[ServerSentEvent]:
    async for e in events():
        yield ServerSentEvent(data=e, event="update", id=str(e["seq"]))
```

```python
# Before: NDJSON by hand
return StreamingResponse((json.dumps(r) + "\n" for r in rows), media_type="application/x-ndjson")

# After: JSON Lines from a typed generator
@app.get("/rows")
async def rows() -> AsyncIterable[Row]:
    async for r in fetch_rows():
        yield r
```

Keep event names, IDs and the media type that clients consume. Details are in
[fastapi-streaming-realtime-builder](../../fastapi-streaming-realtime-builder/SKILL.md).

## Frontend, proxy prefix and telemetry

```python
# Before
app.mount("/", StaticFiles(directory="dist", html=True), name="spa")

# After (API routes take priority; SPA deep links served for HTML navigation)
app.frontend("/", directory="dist")                  # fallback="index.html" to always serve the SPA
```

```bash
# Before: FastAPI(root_path="/api/v1")
fastapi run --root-path /api/v1
```

```python
# Before
FastAPIInstrumentor.instrument_app(app, excluded_urls="healthz")

# After: native spans/metrics/logs; exclusions are a predicate on the ASGI scope
app = FastAPI(telemetry={"exclude": lambda scope: scope["path"] == "/healthz"})
# exporters: keep your providers, or set FASTAPI_OTEL_AUTO_CONFIGURE=true + OTEL_EXPORTER_OTLP_ENDPOINT
```

## Route introspection

```python
# Before (breaks: app.routes is a tree of included routers since 0.137)
paths = [r.path for r in app.routes]

# After
from fastapi.routing import iter_route_contexts
paths = [ctx.path for ctx in iter_route_contexts(app.routes)]
# documented operations only: app.openapi()["paths"]
```

## Start command and packaging

```toml
[project]
requires-python = ">=3.11"
dependencies = ["fastapi[standard]>=0.170.8"]     # was fastapi-slim / fastapi + uvicorn[standard]

[tool.fastapi]
entrypoint = "app.main:app"
```

| Before | After |
|--------|-------|
| `uvicorn app.main:app --reload` | `fastapi dev` |
| `uvicorn app.main:app --host 0.0.0.0 --port 8080 --workers 4` | `fastapi run --port 8080 --workers 4` |
| `gunicorn -k uvicorn.workers.UvicornWorker app.main:app` | `fastapi run --workers N` (or one process per container) |
| `FROM tiangolo/uvicorn-gunicorn-fastapi:python3.10` | `FROM python:3.13-slim` + uv + `CMD ["fastapi", "run"]` |

`fastapi run` binds `0.0.0.0` (Uvicorn defaults to loopback). Pass `--host 127.0.0.1` where loopback-only matters.
