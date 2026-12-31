# SQLModel and SQLAlchemy 2.0 with FastAPI

## Table models vs API schemas

```python
# src/app/models.py
from datetime import datetime, UTC
from sqlmodel import Field, Relationship, SQLModel

class Customer(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True, max_length=320)
    password_hash: str                                   # never in a response schema
    orders: list["Order"] = Relationship(back_populates="customer")

class Order(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    customer_id: int = Field(foreign_key="customer.id", index=True)
    total_cents: int = Field(ge=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), index=True)
    customer: Customer | None = Relationship(back_populates="orders")
```

```python
# src/app/schemas/orders.py
class OrderPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    total_cents: int
    created_at: datetime
```

Return `OrderPublic` (or use `response_model=OrderPublic` when returning the table object). Pydantic reads attributes
with `from_attributes=True` and FastAPI drops everything else, including `password_hash`.

## Sync repository (SQLModel)

```python
class OrderRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def page(self, customer_id: int, limit: int, before: datetime | None) -> Sequence[Order]:
        stmt = select(Order).where(Order.customer_id == customer_id)
        if before is not None:
            stmt = stmt.where(Order.created_at < before)      # keyset pagination
        return self.session.exec(stmt.order_by(Order.created_at.desc(), Order.id.desc()).limit(limit)).all()

    def add(self, order: Order) -> Order:
        self.session.add(order)
        self.session.commit()
        self.session.refresh(order)
        return order

def get_order_repository(session: SessionDep) -> OrderRepository:
    return OrderRepository(session)
```

For a write that spans several repositories, commit once in the service. `with session.begin():` gives you a unit of
work that rolls back on any exception.

## Async wiring (SQLAlchemy 2.0)

```python
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

async def get_engine(settings: LifespanSettings) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        settings.database_url,                # postgresql+asyncpg://... or postgresql+psycopg://...
        pool_size=settings.db_pool_size, max_overflow=settings.db_max_overflow, pool_pre_ping=True,
    )
    yield engine
    await engine.dispose()

EngineDep = Annotated[AsyncEngine, Depends(get_engine, scope="lifespan")]

async def get_sessionmaker(engine: EngineDep) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)

SessionMakerDep = Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker, scope="lifespan")]

async def get_session(factory: SessionMakerDep) -> AsyncIterator[AsyncSession]:
    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise

SessionDep = Annotated[AsyncSession, Depends(get_session, max_concurrency=15)]

@router.get("/{order_id}")
async def get_order(order_id: int, session: SessionDep) -> OrderPublic:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "Order not found")
    return order
```

Async rules:
- `expire_on_commit=False`. Otherwise reading `order.id` after `commit()` triggers lazy IO and raises
  `MissingGreenlet`.
- Lazy relationship loading doesn't work in async. Use `selectinload()`/`joinedload()` or
  `lazy="raise"` to catch mistakes early.
- One `AsyncSession` per task. Never share it across `asyncio.gather()` branches.
- With SQLModel async, use `sqlmodel.ext.asyncio.session.AsyncSession` and `await session.exec(select(...))`.

## N+1 queries

```python
# Bad: one query per order for its customer
orders = session.exec(select(Order).limit(50)).all()
names = [o.customer.email for o in orders]

# Good: two queries total
from sqlalchemy.orm import selectinload
orders = session.exec(select(Order).options(selectinload(Order.customer)).limit(50)).all()
```

Turn on `echo=True` in development, or count statements with an event listener in tests, to catch regressions.

## Long responses and streaming

- A streaming endpoint that reads rows while yielding needs the session for the whole response. Keep the default
  request scope and use `yield_per()`/server-side cursors for big exports.
- If only an authorization check needs the database, take the session with `Depends(get_session, scope="function")` so
  the connection returns to the pool before streaming starts.

## PgBouncer, replicas, timeouts

- PgBouncer in transaction mode: keep `pool_size` small per worker. With asyncpg, set
  `connect_args={"statement_cache_size": 0}` and `prepared_statement_cache_size=0` in the URL query. psycopg 3 needs
  `prepare_threshold=None`.
- Statement timeouts: `connect_args={"options": "-c statement_timeout=5000"}` (psycopg) or the server setting per role.
  Every request needs an upper bound.
- Replicas: create `get_read_engine`/`ReadSessionDep` and use it only on GET routes that tolerate lag. Never read your
  own write from the replica in the same request.
