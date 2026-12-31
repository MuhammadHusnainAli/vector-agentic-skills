# Endpoint Implementations

All examples follow the same design:

- `/livez` does no I/O and answers in microseconds.
- `/readyz` reads results that a background task refreshes every few seconds, so probe traffic never fans out to
  dependencies and a slow dependency can't make the probe time out.
- A `draining` flag flips readiness to 503 on shutdown.
- Each dependency check has its own timeout below the probe timeout.

## Python / FastAPI (0.170+)

```python
import asyncio
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse

HEALTH_JSON = "application/health+json"


@dataclass
class Health:
    draining: bool = False
    checks: dict[str, dict] = field(default_factory=dict)
    critical: set[str] = field(default_factory=lambda: {"postgres"})

    def status(self) -> str:
        if self.draining or any(self.checks.get(c, {}).get("status") != "pass" for c in self.critical):
            return "fail"
        return "warn" if any(c["status"] != "pass" for c in self.checks.values()) else "pass"


async def check(name: str, probe, timeout: float = 1.0) -> dict:
    start = time.perf_counter()
    try:
        await asyncio.wait_for(probe(), timeout)
        status, output = "pass", None
    except Exception as exc:               # timeouts and connection errors alike
        status, output = "fail", type(exc).__name__
    return {"status": status, "observedValue": round((time.perf_counter() - start) * 1000),
            "observedUnit": "ms", "output": output}


async def health_state(db: DBPoolDep, redis: RedisDep) -> AsyncIterator[Health]:   # lifespan-scoped deps
    health = Health()

    async def refresh() -> None:
        while True:
            results = await asyncio.gather(
                check("postgres", lambda: db.execute("SELECT 1")),
                check("redis", redis.ping, timeout=0.5),
            )
            health.checks = dict(zip(["postgres", "redis"], results))
            await asyncio.sleep(5)

    task = asyncio.create_task(refresh())
    yield health
    health.draining = True                 # lifespan shutdown: runs after the server stops accepting
    task.cancel()


HealthDep = Annotated[Health, Depends(health_state, scope="lifespan")]
app = FastAPI()


@app.get("/livez", include_in_schema=False)
def livez() -> dict[str, str]:
    return {"status": "pass"}


@app.get("/readyz", include_in_schema=False)
def readyz(health: HealthDep) -> JSONResponse:
    status = health.status()
    return JSONResponse({"status": status}, status_code=503 if status == "fail" else 200,
                        media_type=HEALTH_JSON, headers={"Cache-Control": "no-store"})
```

Shutdown with Uvicorn (`fastapi run` uses it): on SIGTERM Uvicorn stops accepting connections right away and waits for
in-flight requests (`--timeout-graceful-shutdown` on `uvicorn` to cap it), then runs lifespan shutdown. Because the
listener closes immediately, the draining window must come from the platform: a `preStop` sleep in Kubernetes, or the
load balancer's deregistration delay. Exclude `/livez` and `/readyz` from access logs and tracing (FastAPI's native
OpenTelemetry: `FastAPI(telemetry={"exclude": ...})`).

## Node.js / Express

```ts
import express from "express";

let draining = false;
let checks: Record<string, { status: "pass" | "fail"; ms: number }> = {};

async function timed(name: string, fn: () => Promise<unknown>, timeoutMs = 1000) {
  const start = Date.now();
  try {
    await Promise.race([fn(), new Promise((_, rej) => setTimeout(() => rej(new Error("timeout")), timeoutMs))]);
    checks[name] = { status: "pass", ms: Date.now() - start };
  } catch {
    checks[name] = { status: "fail", ms: Date.now() - start };
  }
}
setInterval(() => { void timed("postgres", () => pool.query("SELECT 1")); void timed("redis", () => redis.ping(), 500); }, 5000).unref();

const app = express();
app.get("/livez", (_req, res) => res.json({ status: "pass" }));
app.get("/readyz", (_req, res) => {
  const fail = draining || checks.postgres?.status !== "pass";
  res.status(fail ? 503 : 200).type("application/health+json").set("Cache-Control", "no-store")
     .send({ status: fail ? "fail" : "pass" });
});

const server = app.listen(8080);
process.on("SIGTERM", () => {
  draining = true;                                   // readiness fails; LB stops sending
  setTimeout(() => {
    server.close(() => process.exit(0));             // finish in-flight, then exit
    server.closeIdleConnections();                   // drop idle keep-alive sockets (Node 18.2+)
    setTimeout(() => process.exit(1), 20_000).unref();
  }, 10_000);                                        // drain window (skip if preStop already sleeps)
});
```

## Go (net/http)

```go
var draining atomic.Bool
var dbOK atomic.Bool

func main() {
    ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, os.Interrupt)
    defer stop()

    go func() {                                        // background dependency check
        for t := time.NewTicker(5 * time.Second); ; <-t.C {
            c, cancel := context.WithTimeout(ctx, time.Second)
            dbOK.Store(db.PingContext(c) == nil)
            cancel()
        }
    }()

    mux := http.NewServeMux()
    mux.HandleFunc("GET /livez", func(w http.ResponseWriter, _ *http.Request) { w.Write([]byte(`{"status":"pass"}`)) })
    mux.HandleFunc("GET /readyz", func(w http.ResponseWriter, _ *http.Request) {
        w.Header().Set("Content-Type", "application/health+json")
        if draining.Load() || !dbOK.Load() {
            w.WriteHeader(http.StatusServiceUnavailable)
            w.Write([]byte(`{"status":"fail"}`))
            return
        }
        w.Write([]byte(`{"status":"pass"}`))
    })
    srv := &http.Server{Addr: ":8080", Handler: mux, ReadHeaderTimeout: 5 * time.Second}
    go srv.ListenAndServe()

    <-ctx.Done()
    draining.Store(true)
    time.Sleep(10 * time.Second)                       // let endpoints deregister
    shutdownCtx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
    defer cancel()
    srv.Shutdown(shutdownCtx)                          // stops accepting, waits for in-flight
}
```

## Spring Boot Actuator

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true                  # /actuator/health/liveness and /actuator/health/readiness
      show-details: when-authorized
      group:
        readiness:
          include: readinessState, db, redis      # critical dependencies only
        liveness:
          include: livenessState                  # never db
  endpoints:
    web:
      exposure:
        include: health
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
```

On shutdown Spring publishes `ReadinessState.REFUSING_TRAFFIC` automatically. Custom checks implement
`HealthIndicator`; mark slow ones with a cache (`management.endpoint.health.cache.time-to-live`) or run them on a schedule.

## Dependency check rules

| Rule | Why |
|------|-----|
| Cheapest real operation (`SELECT 1`, `PING`, HEAD on a status endpoint) | Probes run constantly |
| Timeout per check below probe timeout; run checks concurrently | A slow dependency must yield `fail`, not a probe timeout |
| Background refresh or cache 2-5 s | 200 pods x probe every 5 s x 5 dependencies is real load |
| Don't check other services' `/readyz` transitively | One unhealthy leaf takes out the whole graph |
| Circuit-broken optional dependencies report `warn` | Serve degraded rather than drop capacity |
| Count pool saturation as not-ready only with hysteresis | Avoids flapping instances in and out under load |
