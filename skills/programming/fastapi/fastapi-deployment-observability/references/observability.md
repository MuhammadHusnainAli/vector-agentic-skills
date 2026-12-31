# Observability for FastAPI (native OpenTelemetry, logs, metrics)

## Native OpenTelemetry (FastAPI 0.142+)

FastAPI creates an HTTP server span per request (route template as the span name, semantic-convention attributes),
request metrics and log correlation. It uses whatever tracer and meter providers are configured in the process.

### Option A: let FastAPI configure exporters (simplest)

```bash
pip install "fastapi[standard]"          # includes the OpenTelemetry SDK and OTLP exporter extras
export FASTAPI_OTEL_AUTO_CONFIGURE=true  # opt-in since 0.143
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=prod,service.version=1.4.2
```

The same is possible in code with `FastAPI(telemetry={"auto_configure": True})`. FastAPI Cloud turns this on for you.

### Option B: you configure the providers (Azure Monitor distro, Logfire, a custom SDK)

```python
# src/app/core/telemetry.py  (call before creating the app)
from azure.monitor.opentelemetry import configure_azure_monitor


def setup_telemetry(settings) -> None:
    configure_azure_monitor(
        connection_string=settings.appinsights_connection_string.get_secret_value(),
        enable_live_metrics=True,
    )
```

Leave `FASTAPI_OTEL_AUTO_CONFIGURE` unset so only one exporter path exists. FastAPI's native spans flow into the
providers the distro configured. Remove `FastAPIInstrumentor().instrument_app(app)` and any FastAPI instrumentation
done by `opentelemetry-instrument`, or you get duplicate server spans. Keep the instrumentation for SQLAlchemy, httpx,
Redis and Azure SDKs. Details: [azure-monitor-observability](../../../../cloud/azure/azure-monitor-observability/SKILL.md).

### Excluding noise

```python
def exclude_telemetry(scope) -> bool:
    return scope.get("path", "").startswith(("/health", "/metrics"))


app = FastAPI(telemetry={"exclude": exclude_telemetry})
```

### Custom spans and attributes

```python
from opentelemetry import trace

tracer = trace.get_tracer("app.orders")


async def place_order(cmd: PlaceOrder) -> Order:
    with tracer.start_as_current_span("orders.place") as span:
        span.set_attribute("order.items", len(cmd.items))         # low-cardinality, no PII
        ...
```

Don't put user IDs, emails or raw SQL with values into attributes. Hash them or leave them out. High-cardinality
attributes make metrics expensive.

## Collector in front of the backend

Run an OpenTelemetry Collector (sidecar or gateway) when you need tail sampling, redaction or multiple backends. Export
from the app with OTLP only. A minimal pipeline needs `memory_limiter` first, then `batch`, plus an attributes
processor that deletes `http.request.header.authorization`. Lint it with
[opentelemetry-tracing-instrumenter](../../../backend-apis/opentelemetry-tracing-instrumenter/SKILL.md).

## Structured logging with trace correlation

```python
import logging
import sys

from opentelemetry import trace
from pythonjsonlogger.json import JsonFormatter


class TraceContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        ctx = trace.get_current_span().get_span_context()
        record.trace_id = format(ctx.trace_id, "032x") if ctx.is_valid else None
        record.span_id = format(ctx.span_id, "016x") if ctx.is_valid else None
        return True


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter("%(asctime)s %(levelname)s %(name)s %(message)s %(trace_id)s %(span_id)s"))
    handler.addFilter(TraceContextFilter())
    logging.basicConfig(level=level, handlers=[handler], force=True)
```

Request ID middleware (echo or create, return it to the caller):

```python
@app.middleware("http")
async def request_id(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex
    response = await call_next(request)
    response.headers["x-request-id"] = rid
    return response
```

Logs go to stdout. The platform ships them: Container Apps and App Service to Log Analytics, Kubernetes to your agent.
Don't write log files inside containers.

## Metrics worth having

| Signal | Source | Alert idea |
|--------|--------|-----------|
| Request rate, latency histogram, status codes per route | FastAPI native metrics (`http.server.request.duration`) | p99 above SLO for 10 min; 5xx ratio burn rate |
| DB pool in use / waits | SQLAlchemy instrumentation or pool events | waits > 0 sustained -> pool or `max_concurrency` too small |
| Upstream call latency and errors | httpx instrumentation | dependency error rate |
| Event-loop lag | custom gauge (see the performance tuner's loop monitor) | lag > 100 ms |
| Process CPU and memory, restarts | platform metrics | memory near the limit, restart loops |
| Queue depth / age for background work | broker metrics | oldest message age |

## Dashboards and SLOs

- One dashboard per service: golden signals per route (top 10 by traffic), dependency latency, saturation and deploy
  markers.
- SLOs on user-facing routes, for example 99.9% of requests successful and 99% under 300 ms over 28 days. Alert on
  multi-window burn rates (2% of budget in 1 h, 5% in 6 h), not on single errors.
- Keep trace sampling parent-based. 100% in staging. In production, use a ratio plus tail sampling on errors and slow
  traces in the Collector.

## Verification after deploy

1. Call a real route through the public URL and find its trace in the backend within a minute.
2. Check that the span's `url.scheme` is `https` and `client.address` is the real client (proves `--proxy-headers` works).
3. Check that health routes produce no spans.
4. Trigger a handled 404 and an unhandled 500 in staging, and confirm the error shows up in traces and logs with the
   same `trace_id`.
