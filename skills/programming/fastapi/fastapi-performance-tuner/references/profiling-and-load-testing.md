# Profiling and Load Testing FastAPI

## Find where time goes

| Tool | Use it for | Command |
|------|-----------|---------|
| OpenTelemetry spans (native in FastAPI 0.142+) | Per-route latency, slow dependencies and DB/HTTP calls in production | See [fastapi-deployment-observability](../../fastapi-deployment-observability/SKILL.md) |
| `py-spy top --pid <worker>` | What a live worker is doing right now (no restart, low overhead) | `py-spy top --pid 1234` |
| `py-spy dump --pid <worker>` | Stuck or stalled worker: every thread's stack | `py-spy dump --pid 1234 --native` |
| `py-spy record` | Flame graph under load | `py-spy record -o profile.svg --pid 1234 --duration 60` |
| `pyinstrument` | One slow request in development | middleware below |
| asyncio debug mode | Callbacks that block the loop longer than 100 ms | `PYTHONASYNCIODEBUG=1` |

Development-only profiling middleware:

```python
if settings.profiling:
    from pyinstrument import Profiler

    @app.middleware("http")
    async def profile_request(request: Request, call_next):
        if request.query_params.get("profile") != "1":
            return await call_next(request)
        profiler = Profiler(async_mode="enabled")
        profiler.start()
        await call_next(request)
        profiler.stop()
        return HTMLResponse(profiler.output_html())
```

Event-loop stall detector (log when the loop is late by more than 50 ms):

```python
async def loop_lag_monitor():
    async def watch():
        while True:
            start = time.perf_counter()
            await anyio.sleep(0.5)
            lag = time.perf_counter() - start - 0.5
            if lag > 0.05:
                logger.warning("event loop lag %.0f ms", lag * 1000)
    async with anyio.create_task_group() as tg:
        tg.start_soon(watch)
        yield
        tg.cancel_scope.cancel()


app = FastAPI(dependencies=[Depends(loop_lag_monitor, scope="lifespan")])
```

## Load testing

### k6

```javascript
// load/orders.js  ->  k6 run load/orders.js
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    ramp: { executor: "ramping-arrival-rate", startRate: 50, timeUnit: "1s", preAllocatedVUs: 200,
            stages: [{ target: 200, duration: "2m" }, { target: 800, duration: "5m" }, { target: 800, duration: "5m" }] },
  },
  thresholds: { http_req_failed: ["rate<0.01"], http_req_duration: ["p(95)<200", "p(99)<500"] },
};

export default function () {
  const r = http.get(`${__ENV.BASE_URL}/v1/orders?limit=20`, { headers: { Authorization: `Bearer ${__ENV.TOKEN}` } });
  check(r, { "status 200": (res) => res.status === 200 });
}
```

Use an arrival-rate executor (open model) so a slow server doesn't quietly lower the offered load.

### Locust

```python
from locust import FastHttpUser, between, task


class ApiUser(FastHttpUser):
    wait_time = between(0.5, 2)

    @task(5)
    def list_orders(self):
        self.client.get("/v1/orders?limit=20", headers={"Authorization": f"Bearer {self.environment.parsed_options.token}"})

    @task(1)
    def create_order(self):
        self.client.post("/v1/orders", json={"sku": "A-1", "quantity": 1}, headers={"Idempotency-Key": str(uuid4())})
```

### Rules for meaningful results

- Use a production-like environment: same instance size, same database tier, production-sized data, the real
  network path (proxy and TLS).
- Warm up for 1-2 minutes before measuring. Record p50/p95/p99, error rate, CPU, memory, DB connections and pool waits.
- Increase load until a threshold breaks. The highest rate before the knee is your per-instance capacity. Plan to run
  at about 60% of it.
- Change one thing at a time, and re-run the same script after every change.

## Sizing with Little's law

In-flight requests = arrival rate x latency. At 800 req/s and a 120 ms p95, about 96 requests are in flight.

- Async handlers: in-flight requests cost memory and sockets, not threads.
- Sync handlers: each in-flight request holds a thread, so 96 in flight across 4 workers is 24 threads per worker.
  That fits the 40-token default. At a 900 ms p95 it doesn't fit.
- CPU: 800 req/s x 6 ms CPU = 4.8 cores busy. At a 60% target that is 8 vCPUs, for example two 4-vCPU instances.

`scripts/worker_plan.py` does this arithmetic and flags the limits.

## Workers or replicas?

| Platform | Recommendation |
|----------|----------------|
| VM / App Service | `fastapi run --workers <vCPUs>` (or Gunicorn with Uvicorn workers if you need its process management) |
| Kubernetes / Azure Container Apps | 1-2 workers per replica, scale replicas on CPU or HTTP concurrency, set CPU requests to match workers |
| Azure Functions (ASGI) | the platform scales instances; tune per-instance HTTP concurrency instead of workers |
| Serverless with scale-to-zero | keep startup fast: lazy-import heavy modules, small images ([serverless-cold-start-optimizer](../../../backend-apis/serverless-cold-start-optimizer/SKILL.md)) |

Each worker process loads the whole app, so memory per instance = workers x worker RSS. ML models loaded per worker
multiply that cost. For those, use fewer workers with async I/O, or a separate model server.
