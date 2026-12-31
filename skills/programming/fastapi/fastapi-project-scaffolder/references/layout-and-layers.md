# Layout and Layers

## Folder responsibilities

| Path | Contains | Must not contain |
|------|----------|------------------|
| `src/app/main.py` | `app = FastAPI(...)`, `include_router` calls, app-wide settings (body limit, docs URLs), `app.mcp()` | Business logic, engine creation |
| `src/app/core/config.py` | `Settings`, `get_settings()`, `SettingsDep` | Anything that does I/O at import |
| `src/app/api/deps.py` | Reusable `Annotated` aliases: services, current user, pagination | Route handlers |
| `src/app/api/routers/<resource>.py` | `router = APIRouter(prefix=..., tags=[...])`, one function per HTTP operation, `HTTPException` mapping | SQL, HTTP calls to other services |
| `src/app/schemas/<resource>.py` | `XCreate`, `XUpdate`, `XPublic`, parameter models (`Pagination`, filters) | Table models with secrets |
| `src/app/services/<resource>.py` | Business rules, orchestration, transactions across repositories | `fastapi` imports, `Request` objects |
| `src/app/repositories/<resource>.py` | Queries for one aggregate, plus a `get_<x>_repository` dependency | Business rules, HTTP errors |
| `src/app/db.py` | `get_engine` (lifespan), `get_session` (request), `EngineDep`, `SessionDep` | Models |
| `src/app/models.py` (or `models/`) | SQLModel/SQLAlchemy table models | Request/response-only fields |
| `tests/` | `conftest.py` fixtures, one test module per router | Real network calls |

The only exception to "services don't import FastAPI" is the dependency factory (`get_item_service`) in `api/deps.py`.
That is the seam where FastAPI wires the layers together.

## Wiring one resource end to end

```python
# src/app/schemas/orders.py
from pydantic import BaseModel, ConfigDict, Field

class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sku: str = Field(min_length=1, max_length=40)
    quantity: int = Field(ge=1, le=1000)

class OrderPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: str
    quantity: int
```

```python
# src/app/repositories/orders.py
from sqlmodel import Session, select
from app.db import SessionDep
from app.models import Order

class OrderRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, order: Order) -> Order:
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        return order

def get_order_repository(session: SessionDep) -> OrderRepository:
    return OrderRepository(session)
```

```python
# src/app/api/deps.py (add)
def get_order_service(repo: Annotated[OrderRepository, Depends(get_order_repository)]) -> OrderService:
    return OrderService(repo)

OrderServiceDep = Annotated[OrderService, Depends(get_order_service)]
```

```python
# src/app/api/routers/orders.py
router = APIRouter(prefix="/orders", tags=["orders"])

@router.post("", status_code=status.HTTP_201_CREATED, operation_id="create_order")
def create_order(payload: OrderCreate, service: OrderServiceDep) -> OrderPublic:
    return service.place(payload)
```

```python
# src/app/main.py
app.include_router(orders.router, prefix="/v1")
```

## Splitting a grown `main.py`

1. Freeze the contract. Dump `app.openapi()` to `openapi.before.json`.
2. Create `core/config.py` and replace every `os.environ[...]` with `SettingsDep` or `get_settings()`.
3. Move each group of routes to `api/routers/<resource>.py` without changing paths, `operation_id`s or response models.
   Use `APIRouter(prefix=...)`, not path strings concatenated by hand.
4. Move request/response classes to `schemas/`. Move the database code to `repositories/`, and the rules left in the
   handlers to `services/`.
5. Replace `app.state.x` and `@app.on_event` with lifespan dependencies (see
   [fastapi-dependency-injection-designer](../../fastapi-dependency-injection-designer/SKILL.md)).
6. Dump `app.openapi()` again and run
   [openapi_compare.py](../../fastapi-code-enhancer/scripts/openapi_compare.py) `openapi.before.json openapi.after.json`.
   The result must show no breaking changes.

## Larger codebases

Past roughly 15 resources, group by feature instead of by layer. Each feature keeps the same four layers:

```
src/app/features/billing/{router.py, schemas.py, service.py, repository.py}
src/app/features/catalog/{router.py, schemas.py, service.py, repository.py}
```

The rules stay the same: one router per feature, services free of FastAPI, resources injected. Cross-feature calls
go through services, never through another feature's repository.

## Module-level app versus a factory

The FastAPI agent guidance prefers a module-level `app = FastAPI()` with dependencies over `create_app()`. Tests
change behaviour with `app.dependency_overrides`, and lifespan dependencies make setup lazy, so a factory adds an
indirection without a benefit. Keep a factory only when one process really serves several differently configured apps.
