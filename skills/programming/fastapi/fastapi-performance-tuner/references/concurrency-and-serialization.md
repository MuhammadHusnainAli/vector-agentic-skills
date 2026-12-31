# Concurrency and Serialization (FastAPI 0.170+)

## Choosing `def` or `async def`

```
Does every I/O call in the function have an awaitable API you actually await?
├── yes -> async def
└── no / not sure
    ├── most of the function is blocking  -> def (FastAPI runs it in the threadpool)
    └── one blocking call in async code    -> await asyncify(blocking_fn)(args)
CPU-bound for more than a few ms?          -> process pool or a task queue, never the event loop
```

Dependencies follow the same rule, and a route can mix them: an `async def` route may use a `def` dependency (it runs
in a thread) and vice versa.

## Asyncer

```python
from asyncer import asyncify, syncify


@router.get("/reports/{report_id}")
async def get_report(report_id: int, client: ClientDep) -> Report:
    meta = await client.get(f"/meta/{report_id}")              # async I/O on the loop
    pdf = await asyncify(render_pdf)(meta.json())              # blocking library in a worker thread
    return Report(id=report_id, size=len(pdf))


@router.get("/legacy")
def legacy_endpoint() -> dict:                                # runs in a thread
    value = syncify(fetch_async_value)()                      # call async code from the thread
    return {"value": value}
```

## Threadpool limiter

Every `def` route and dependency, plus `asyncify` and `run_in_threadpool`, takes one token from AnyIO's default
limiter (40 tokens per process). When all tokens are in use, the next sync call waits. Latency climbs while CPU looks
idle.

```python
import anyio.to_thread


def raise_thread_limit() -> None:
    anyio.to_thread.current_default_thread_limiter().total_tokens = 100


app = FastAPI(dependencies=[Depends(raise_thread_limit, scope="lifespan")])
```

Raise it only when the threads mostly wait on I/O. Each thread costs memory (about 8 MB of virtual stack, much less
resident), and the GIL still serializes Python bytecode.

## CPU-bound work

```python
from concurrent.futures import ProcessPoolExecutor

import anyio


def process_pool():
    with ProcessPoolExecutor(max_workers=2) as pool:      # created once per worker, shut down at exit
        yield pool


PoolDep = Annotated[ProcessPoolExecutor, Depends(process_pool, scope="lifespan")]


@router.post("/thumbnails")
async def thumbnail(file: UploadFile, pool: PoolDep) -> Thumb:
    data = await file.read()
    loop = asyncio.get_running_loop()
    out = await loop.run_in_executor(pool, make_thumbnail, data)   # make_thumbnail must be picklable (module level)
    return Thumb(size=len(out))
```

For work longer than a request timeout, accept with `202` and hand it to a queue (Celery, Azure Service Bus +
Functions, Arq).

Free-threaded CPython 3.14t is supported by FastAPI (0.136+). It lets threads run Python code in parallel, but check
that every C extension you use supports it before relying on it.

## Lifespan resources and concurrency limits

```python
async def http_client():
    async with httpx2.AsyncClient(base_url=settings.rates_url, timeout=httpx2.Timeout(5.0, connect=2.0),
                                  limits=httpx2.Limits(max_connections=100, max_keepalive_connections=20)) as c:
        yield c


ClientDep = Annotated[httpx2.AsyncClient, Depends(http_client, scope="lifespan")]


def get_session(engine: EngineDep):
    with Session(engine) as session:
        yield session


# pool_size=10 on the engine -> at most 10 concurrent sessions per worker
SessionDep = Annotated[Session, Depends(get_session, max_concurrency=10)]
```

- `max_concurrency` waits without occupying a worker thread. A `yield` dependency keeps its slot until cleanup, which
  happens after the response is sent for the default `scope="request"`. Use `scope="function"` when the session isn't
  needed while the response streams.
- Every worker process has its own limit and its own pool. The total across processes must fit the database's
  `max_connections`.

## Serialization

| Pattern | Speed | Notes |
|---------|-------|-------|
| `-> OrderPublic`, then `return order` | fastest | Pydantic validates and serializes in Rust (0.130+) |
| `response_model=OrderPublic`, return ORM row | fast | Needs `from_attributes=True` on the model |
| `return JSONResponse(jsonable_encoder(order))` | slow | Python-level encoding, no filtering |
| `ORJSONResponse` / `UJSONResponse` | deprecated | Remove. Return typed values instead |
| `Response(content=prebuilt_bytes, media_type="application/json")` | fastest for cached blobs | Skips validation, so only for trusted pre-serialized data |

Keep public response models lean. A list endpoint returning 50 fields per item when the UI uses 6 wastes CPU and bandwidth.

## Streaming large responses

```python
@router.get("/exports/orders")
async def export_orders(session: AsyncSessionDep) -> AsyncIterable[OrderRow]:      # JSON Lines (0.134+)
    result = await session.stream_scalars(select(Order).execution_options(yield_per=500))
    async for order in result:
        yield OrderRow.model_validate(order)
```

Memory stays flat no matter how many rows there are. Keep the session at the default request scope so it lives until
the stream ends. SSE and WebSockets: [fastapi-streaming-realtime-builder](../../fastapi-streaming-realtime-builder/SKILL.md).

## Caching

```python
@router.get("/catalog/{sku}")
async def get_product(sku: str, response: Response, cache: RedisDep, repo: ProductRepoDep) -> ProductPublic:
    if (hit := await cache.get(f"product:{sku}")) is not None:
        response.headers["Cache-Control"] = "public, max-age=60"
        return ProductPublic.model_validate_json(hit)
    product = ProductPublic.model_validate(await repo.get(sku))
    await cache.set(f"product:{sku}", product.model_dump_json(), ex=300)
    response.headers["Cache-Control"] = "public, max-age=60"
    return product
```

## Compression and payloads

- Compress at the proxy or CDN if possible. Otherwise use `app.add_middleware(GZipMiddleware, minimum_size=1024)`.
- Don't gzip SSE streams or already-compressed files.
- Set `max_body_size` so huge bodies are rejected early (413) rather than parsed
  ([fastapi-security-hardener](../../fastapi-security-hardener/SKILL.md)).
