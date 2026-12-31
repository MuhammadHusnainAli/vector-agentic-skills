# SDK Setup

## Environment variables (all SDKs)

| Variable | Example | Notes |
|----------|---------|-------|
| `OTEL_SERVICE_NAME` | `orders-api` | Required in practice; stable across versions |
| `OTEL_RESOURCE_ATTRIBUTES` | `service.version=1.4.2,deployment.environment.name=prod` | Comma-separated |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://otel-collector:4318` | Base URL; SDKs append `/v1/traces` etc. for HTTP |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | `http/protobuf` or `grpc` | Port 4318 for HTTP, 4317 for gRPC |
| `OTEL_EXPORTER_OTLP_HEADERS` | `api-key=...` | Vendor auth; keep in a secret store |
| `OTEL_TRACES_SAMPLER` / `_ARG` | `parentbased_traceidratio` / `0.1` | Head sampling, respecting the caller's decision |
| `OTEL_PROPAGATORS` | `tracecontext,baggage` | Default in most SDKs |
| `OTEL_SEMCONV_STABILITY_OPT_IN` | `http` or `http/dup` | Switch older instrumentations to stable HTTP names |
| `OTEL_SDK_DISABLED` | `true` | Kill switch |

## Python

### FastAPI 0.142+ (native)

FastAPI records HTTP request and WebSocket spans, request metrics and error logs itself (installed with
`fastapi[standard]`). It uses whatever global providers are configured; it only adds exporters when
`FASTAPI_OTEL_AUTO_CONFIGURE=true` (opt-in since 0.143) and an OTLP endpoint is set.

```bash
export FASTAPI_OTEL_AUTO_CONFIGURE=true
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
fastapi run
```

```python
app = FastAPI(telemetry={
    "exclude": lambda scope: scope["path"] in ("/livez", "/readyz", "/metrics"),
    "operation_spans": True,          # spans for dependency resolution, endpoint, serialization, BackgroundTasks
})
```

Remove `FastAPIInstrumentor.instrument_app(app)` and the FastAPI part of `opentelemetry-instrument` when moving to the
native support, or spans are duplicated. Keep library instrumentations (SQLAlchemy, httpx, redis, psycopg).

### Plain SDK (any Python service, workers)

```python
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

provider = TracerProvider(resource=Resource.create({"service.name": "orders-worker",
                                                    "service.version": "1.4.2"}))
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))   # endpoint from env
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("orders.billing")

def charge(order_id: str) -> None:
    with tracer.start_as_current_span("charge order") as span:
        span.set_attribute("app.order.id", order_id)        # app.* namespace for custom attributes
        try:
            gateway.charge(order_id)
        except PaymentDeclined as exc:
            span.record_exception(exc)
            span.set_status(trace.StatusCode.ERROR)
            span.set_attribute("error.type", type(exc).__name__)
            raise
```

Zero-code alternative: `pip install opentelemetry-distro opentelemetry-exporter-otlp`, `opentelemetry-bootstrap -a install`,
then `opentelemetry-instrument python app.py`. Pre-fork servers (Gunicorn): initialise the SDK in each worker
(`post_fork` hook), not in the master.

### Azure Monitor

`pip install azure-monitor-opentelemetry` and call `configure_azure_monitor()` at startup with
`APPLICATIONINSIGHTS_CONNECTION_STRING` set. It configures providers, exporters and common instrumentations; FastAPI's
native instrumentation then reports through those providers (leave `FASTAPI_OTEL_AUTO_CONFIGURE` off to avoid a second
exporter). Fleet-wide, prefer the Collector with the Azure Monitor exporter. Details:
[azure-monitor-observability](../../../../cloud/azure/azure-monitor-observability/SKILL.md).

## Node.js

```js
// instrumentation.mjs, loaded before the app: node --import ./instrumentation.mjs server.mjs
import { NodeSDK } from "@opentelemetry/sdk-node";
import { getNodeAutoInstrumentations } from "@opentelemetry/auto-instrumentations-node";
import { OTLPTraceExporter } from "@opentelemetry/exporter-trace-otlp-proto";

const sdk = new NodeSDK({
  traceExporter: new OTLPTraceExporter(),            // endpoint and service name from env
  instrumentations: [getNodeAutoInstrumentations({
    "@opentelemetry/instrumentation-fs": { enabled: false },          // noisy
    "@opentelemetry/instrumentation-http": {
      ignoreIncomingRequestHook: (req) => ["/livez", "/readyz"].includes(req.url ?? ""),
    },
  })],
});
sdk.start();
process.on("SIGTERM", () => { sdk.shutdown().finally(() => process.exit(0)); });
```

## Go

```go
func initTracing(ctx context.Context) (func(context.Context) error, error) {
    exp, err := otlptracegrpc.New(ctx)                          // OTEL_EXPORTER_OTLP_ENDPOINT
    if err != nil {
        return nil, err
    }
    res, _ := resource.Merge(resource.Default(), resource.NewWithAttributes(semconv.SchemaURL,
        semconv.ServiceName("orders-api"), semconv.ServiceVersion("1.4.2")))
    tp := sdktrace.NewTracerProvider(
        sdktrace.WithBatcher(exp),
        sdktrace.WithResource(res),
        sdktrace.WithSampler(sdktrace.ParentBased(sdktrace.TraceIDRatioBased(0.1))),
    )
    otel.SetTracerProvider(tp)
    otel.SetTextMapPropagator(propagation.NewCompositeTextMapPropagator(propagation.TraceContext{}, propagation.Baggage{}))
    return tp.Shutdown, nil
}

// HTTP server and client
handler := otelhttp.NewHandler(mux, "server")                    // go.opentelemetry.io/contrib/instrumentation/net/http/otelhttp
client := &http.Client{Transport: otelhttp.NewTransport(http.DefaultTransport)}
```

With Go 1.22+ `ServeMux` patterns, set the route on the span (`otelhttp.WithRouteTag` or the labeler) so span names
use the template, not the raw path.

## Java

Attach the agent: `java -javaagent:opentelemetry-javaagent.jar -jar app.jar` with the same `OTEL_*` variables. It
instruments Spring MVC/WebFlux, JDBC, Kafka, gRPC and HTTP clients without code changes. Spring Boot apps that can't
use an agent (native images) use the OpenTelemetry Spring Boot starter. Micrometer Tracing users can bridge to OTel.

## Propagation through queues

```python
from opentelemetry import context, propagate, trace

# producer
headers: dict[str, str] = {}
propagate.inject(headers)                         # adds traceparent / tracestate
producer.send("orders", value=payload, headers=list(headers.items()))

# consumer: one message
ctx = propagate.extract(dict(message.headers))
with tracer.start_as_current_span("process orders", context=ctx, kind=trace.SpanKind.CONSUMER):
    handle(message)

# consumer: a batch -> one span, a link per message
links = [trace.Link(trace.get_current_span(propagate.extract(dict(m.headers))).get_span_context()) for m in batch]
with tracer.start_as_current_span("process orders batch", links=links, kind=trace.SpanKind.CONSUMER):
    handle_batch(batch)
```

Outbox rows store the `traceparent` captured at write time so the relay's publish continues the original trace.

## Log correlation

- Python: the OTel logging handler (`LoggingHandler`) or `opentelemetry-instrumentation-logging` adds `otelTraceID` /
  `otelSpanID` to records; structured loggers (structlog) add `trace_id`/`span_id` from `trace.get_current_span()`.
- Node: pino/winston instrumentations inject `trace_id` and `span_id`.
- Go: `slog` with the otelslog bridge.
- Java: the agent injects `trace_id`/`span_id` into the MDC for Logback and Log4j.
