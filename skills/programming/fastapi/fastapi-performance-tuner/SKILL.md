---
name: fastapi-performance-tuner
description: "Make FastAPI services fast and predictable under load on FastAPI 0.170+: choose def vs async def correctly, find blocking calls on the event loop, size the AnyIO threadpool (40 tokens by default) and worker processes with Little's law, offload CPU work with Asyncer or process pools, return Pydantic models directly so serialization runs in Rust (ORJSONResponse is deprecated), skip jsonable_encoder, cap pooled resources with Depends(max_concurrency=), share HTTP clients and engines as lifespan dependencies, cache, compress, stream large responses, and profile with py-spy or pyinstrument and load-test with k6 or Locust. Ships a worker/threadpool/instance sizing calculator and an AST scanner for time.sleep, requests, sync DB drivers, file I/O, subprocess and password hashing inside async code. Use when a FastAPI app is slow, times out under load, has high p99 latency or event-loop stalls, or when sizing workers and instances before launch."
metadata:
  category: programming
  subcategory: fastapi
  version: "1.0.0"
---

# FastAPI Performance Tuner

Most slow FastAPI services aren't limited by FastAPI. One `time.sleep()` or `requests.get()` inside an `async def`
freezes every request on that worker. A `def` endpoint holding a thread for a 2-second upstream call runs out of the
40 default threadpool tokens at 20 requests per second per worker. A fresh `httpx` client per request redoes TLS
every time. This skill measures first, fixes the event loop and concurrency model, then sizes workers and instances
from real numbers.

## Trigger Conditions

Activate this skill when the user:
- Reports slow endpoints, high p95/p99 latency, timeouts or throughput that won't scale with more instances
- Mixes `async def` and blocking libraries, or doesn't know when to use `def`
- Needs to choose worker counts, instance counts or threadpool size for a launch or a load test
- Asks about serialization speed, `ORJSONResponse`, caching or streaming large payloads

Async fundamentals: [python-asyncio-pattern-advisor](../../python/python-asyncio-pattern-advisor/SKILL.md). Pools:
[database-connection-pool-tuner](../../backend-apis/database-connection-pool-tuner/SKILL.md) and
[fastapi-database-integrator](../fastapi-database-integrator/SKILL.md). Capacity at very large scale:
[rest-api-endpoint-designer](../../backend-apis/rest-api-endpoint-designer/SKILL.md).

## The Concurrency Model in One Table

| You write | Runs on | Blocking call inside it | Use for |
|-----------|---------|-------------------------|---------|
| `async def` route/dependency | the event loop | **stalls every request on the worker** | code that awaits async drivers (`asyncpg`, `httpx2.AsyncClient`, async SQLAlchemy) |
| `def` route/dependency | AnyIO threadpool (40 tokens per worker by default) | fine, but holds a token for its whole duration | blocking libraries, sync ORMs, SDKs without async support |
| `await asyncify(fn)(...)` (Asyncer) | a worker thread | fine | one blocking call inside otherwise async code |
| process pool / task queue | other processes | fine | CPU-heavy work: image/PDF rendering, ML inference, large pandas jobs |

The official guidance: use `def` when you call blocking code **or are unsure**, and `async def` only when everything
inside awaits.

## Core Rules

1. **Measure before changing anything.** Get p50/p95/p99 per route and CPU per request. Native OpenTelemetry
   (0.142+) gives route-level spans ([fastapi-deployment-observability](../fastapi-deployment-observability/SKILL.md)).
   Use `py-spy dump`/`py-spy top` on a live worker and `pyinstrument` for a single slow request.
2. **No blocking calls in `async def`.** Run `scripts/blocking_scan.py`. Replace `requests` with a shared
   `httpx2.AsyncClient`, sync drivers with async ones, `time.sleep` with `await anyio.sleep`. Otherwise make the
   endpoint `def`, or wrap the one call in `asyncify`.
3. **Share expensive objects.** Create HTTP clients, DB engines, Redis pools and ML models once per worker with
   `Depends(factory, scope="lifespan")` (0.166+). Per-request creation costs TLS handshakes and connection setup.
4. **Let Pydantic serialize.** Declare the return type or `response_model` and return the model or ORM object. Since
   0.130, FastAPI serializes with Pydantic's Rust core. `ORJSONResponse`/`UJSONResponse` are deprecated, and
   `JSONResponse(jsonable_encoder(x))` is slower than returning `x`.
5. **Cap shared resources at the dependency.** `DBDep = Annotated[Session, Depends(get_db, max_concurrency=10)]`
   (0.163+) queues extra requests without tying up threads. Define one alias and reuse it, because each new `Depends()`
   creates a separate limit. The limit is per worker process.
6. **Size workers from cores, instances from load.** Use one worker per vCPU (`fastapi run --workers N`), then add
   instances until CPU at peak is at or below about 60%. On Kubernetes or Container Apps, prefer more replicas with 1-2
   workers each so the platform can scale and heal them. Use `scripts/worker_plan.py`.
7. **Threadpool size is a dial, not a fix.** If many `def` handlers wait on I/O, raise the AnyIO limiter in a lifespan
   dependency (`anyio.to_thread.current_default_thread_limiter().total_tokens = 100`). Converting the hot path to async
   is better.
8. **Keep responses small.** Paginate every list. Use `response_model` to drop unused fields. Stream big exports as
   JSON Lines by yielding items (0.134+). Add `GZipMiddleware(minimum_size=1024)` only when no proxy compresses.
9. **Cache at the right layer:** HTTP caching (`Cache-Control`, `ETag`) for public reads, Redis cache-aside for hot
   computed data ([redis-cache-strategy-designer](../../backend-apis/redis-cache-strategy-designer/SKILL.md)), and
   lifespan memoization for static config.
10. **Move slow work out of the request.** Use `BackgroundTasks` only for small fire-and-forget work. Anything that must
    not be lost goes to a queue ([background-job-queue-designer](../../backend-apis/background-job-queue-designer/SKILL.md)).
11. **Keep the server stack current.** `fastapi[standard]` brings `uvicorn[standard]` (uvloop, httptools). Large route
    tables got 2-9x faster routing in 0.168.5, and the upgrade needs no code changes.
12. **Load-test the real path.** Run k6 or Locust against a production-like environment with production data volumes.
    Ramp until p99 breaks, and record the knee.

## Workflow

```
1. BASELINE  -> per-route p50/p95/p99, error rate, CPU per request, worker/instance counts (references/profiling-and-load-testing.md)
2. SCAN      -> python scripts/blocking_scan.py src/app ; fix FPT001-FPT006 first
3. SHARE     -> lifespan dependencies for clients/engines/models; max_concurrency on pooled deps
4. SERIALIZE -> return models, drop jsonable_encoder/ORJSONResponse, trim response models, paginate
5. SIZE      -> python scripts/worker_plan.py --rps ... --p95-ms ... --cpu-ms ... --cores ...
6. CACHE     -> HTTP caching / Redis for hot reads; queues for slow writes
7. VERIFY    -> load test again; compare against the baseline; keep the test in CI or a nightly job
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FPT001 | high | `time.sleep()` in async code |
| FPT002 | high | Synchronous HTTP client in async code |
| FPT003 | high | Synchronous database call in async code |
| FPT004 | medium | `subprocess`/`os.system` in async code |
| FPT005 | medium | Blocking file I/O in async code |
| FPT006 | medium | CPU-heavy work (password hashing, pandas parsing) on the event loop |
| FPT007 | low | Manual `jsonable_encoder` serialization |
| FPT008 | low | `async def` that never awaits |
| WRK001 | high | Planned instances can't carry the target load |
| WRK002 | high | Sync handlers need more threads than the threadpool has |
| WRK003 | medium | CPU utilisation above target at peak |
| WRK004 | medium | More workers than cores |
| WRK005 | low | Single instance |
| WRK006 | medium | Workers don't fit in instance memory |

## Output

A short diagnosis (what limits throughput, with evidence), code changes ordered by impact, the sizing table from
`worker_plan.py` with the exact `fastapi run` command, and a load-test plan with pass/fail thresholds.

## Scripts

```bash
python scripts/blocking_scan.py src/app                                 # blocking calls inside async def
python scripts/worker_plan.py --rps 800 --p95-ms 120 --cpu-ms 6 --cores 4
python scripts/worker_plan.py --rps 800 --p95-ms 900 --cpu-ms 3 --cores 2 --instances 3 --sync-share 0.7 --json
```

`--cpu-ms` is CPU time per request, not wall time. Get it from a profiler or from CPU seconds divided by requests
served. `--sync-share` is the fraction of request time spent in `def` handlers or dependencies that hold a thread.

## Additional Resources

| File | Content |
|------|---------|
| [concurrency-and-serialization.md](references/concurrency-and-serialization.md) | async vs def decision rules, Asyncer, threadpool limiter, process pools, lifespan resources, max_concurrency, serialization, streaming, caching, GZip |
| [profiling-and-load-testing.md](references/profiling-and-load-testing.md) | py-spy, pyinstrument, OpenTelemetry spans, k6 and Locust scripts, reading results, Little's law sizing, worker vs replica strategy |
