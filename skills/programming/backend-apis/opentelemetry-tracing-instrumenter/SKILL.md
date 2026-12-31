---
name: opentelemetry-tracing-instrumenter
description: "Instrument backends with OpenTelemetry so a slow or failing request can be followed across services: traces, metrics and logs with resource attributes and stable semantic conventions (http.request.method, http.route, http.response.status_code, db.system.name), SDK and auto-instrumentation for Python (including FastAPI's native OpenTelemetry), Node.js, Go and Java, W3C traceparent and baggage propagation, context through queues and batches with span links, head and tail sampling, the Collector pipeline (memory_limiter, batch, redaction, tail_sampling) as agent or gateway, export to Azure Monitor, Tempo, Jaeger or vendors, log-trace correlation, and cardinality, PII and cost rules. Ships otel_collector_lint.py, which reviews Collector configs for undefined or unused components, missing batching and memory limits, debug exporters, insecure TLS, missing sampling and unredacted sensitive attributes. Use when adding tracing, debugging broken traces, setting up a Collector or cutting telemetry cost."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# OpenTelemetry Tracing Instrumenter

Distributed tracing pays off only when it is complete. A trace that stops at the message queue, a service that starts a
new trace because it dropped the `traceparent` header, spans named `GET /users/8b1f...` that explode the backend's
index, an `Authorization` header copied into span attributes: each of these makes the data either useless or a
liability. OpenTelemetry gives one vendor-neutral way to produce traces, metrics and logs. This skill sets it up so
context flows through every hop, names and attributes follow the semantic conventions, sensitive data is removed before
it leaves the network, and sampling keeps the bill proportional to the value.

## Trigger Conditions

Activate this skill when the user:
- Adds tracing, metrics or OpenTelemetry to a service, or migrates from a vendor agent (Jaeger client, OpenCensus, APM SDKs)
- Has broken or disconnected traces across HTTP, gRPC, queues or background jobs
- Sets up or reviews an OpenTelemetry Collector configuration
- Needs sampling, PII redaction or telemetry cost control
- Exports to Azure Monitor / Application Insights, Grafana Tempo, Jaeger, Honeycomb or Datadog

FastAPI native instrumentation: [fastapi-deployment-observability](../../fastapi/fastapi-deployment-observability/SKILL.md).
Azure Monitor and KQL: [azure-monitor-observability](../../../cloud/azure/azure-monitor-observability/SKILL.md).
Health endpoints to exclude: [health-check-endpoint-designer](../health-check-endpoint-designer/SKILL.md). Message
headers for propagation: [kafka-producer-consumer-writer](../kafka-producer-consumer-writer/SKILL.md),
[outbox-pattern-implementer](../outbox-pattern-implementer/SKILL.md).

## Building Blocks

| Piece | What to decide |
|-------|----------------|
| Resource | `service.name` (required, stable), `service.version`, `deployment.environment.name`, `service.instance.id`, cloud/k8s attributes from resource detectors |
| Traces | Server/client spans from instrumentation libraries; manual spans only for meaningful internal work |
| Metrics | HTTP server duration histograms (`http.server.request.duration`), runtime metrics, business counters |
| Logs | Existing logger bridged to OTel or trace IDs injected into structured logs |
| Propagation | W3C `traceparent` + `tracestate` (default), `baggage` only for small, non-sensitive keys |
| Export | OTLP to a Collector (agent per node/sidecar, gateway tier), not directly to vendors from every service |
| Sampling | Parent-based head sampling in SDKs; tail sampling in a Collector gateway |

## Semantic Conventions (stable names)

| Area | Attributes | Span name |
|------|-----------|-----------|
| HTTP server | `http.request.method`, `http.route`, `http.response.status_code`, `url.path`, `url.scheme`, `server.address`, `server.port`, `client.address`, `user_agent.original`, `error.type` | `{method} {http.route}` e.g. `GET /users/{id}` |
| HTTP client | `http.request.method`, `url.full`, `server.address`, `server.port`, `http.response.status_code`, `error.type` | `{method}` |
| Database | `db.system.name`, `db.namespace`, `db.collection.name`, `db.operation.name`, `db.query.text` (parameterised only) | `{db.operation.name} {db.collection.name}` |
| Messaging (development status) | `messaging.system`, `messaging.destination.name`, `messaging.operation.type`, `messaging.message.id` | `{operation} {destination}` |

Older names (`http.method`, `http.status_code`, `http.target`, `db.system`, `db.statement`) still appear in older
instrumentations; set `OTEL_SEMCONV_STABILITY_OPT_IN=http` (or `http/dup` while dashboards migrate) where supported.

## Rules

| Rule | Why |
|------|-----|
| Span names and metric labels use templates (`/users/{id}`), never raw IDs | Unbounded cardinality breaks backends and budgets |
| Record errors with `span.record_exception` + status `ERROR` + `error.type` | Error analysis and tail sampling key on these |
| Never put secrets, tokens, cookies, emails or request bodies in attributes | Telemetry stores are broadly readable and long-lived |
| Redact in the Collector as well as in code | Defence in depth for libraries that capture headers |
| Propagate context through queues by injecting into message headers | Otherwise consumers start new traces |
| Batch consumers: one span per batch with links to each message's context | A batch has many parents; links preserve them |
| Exclude health checks and metrics scrapes from tracing | Noise and cost |
| Use the SDK's batch span processor, never the simple processor in production | Synchronous export blocks requests |

## Workflow

```
1. RESOURCE  -> service.name/version/environment; resource detectors for cloud and Kubernetes
2. SDK       -> auto-instrumentation + SDK per language (references/sdk-setup.md)
3. CONTEXT   -> W3C propagation across HTTP/gRPC; inject/extract in queues; links for batches
4. CUSTOM    -> manual spans for business operations; attributes by semantic conventions
5. COLLECTOR -> agent/gateway; memory_limiter first, redaction, sampling, batch (references/collector-and-sampling.md)
6. LINT      -> python scripts/otel_collector_lint.py otel-collector.yaml
7. EXPORT    -> Azure Monitor / Tempo / Jaeger / vendor; correlate logs by trace_id
8. COST      -> sampling rates, attribute limits, retention; dashboards on ingest volume
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| OT001 | high | Sensitive data (Authorization, cookies, emails, bodies with PII) recorded in spans or logs |
| OT002 | high | Context not propagated across a hop (new trace per service or per queue consumer) |
| OT003 | medium | High-cardinality span names or metric labels (raw paths, user IDs) |
| OT004 | medium | Simple/synchronous span processor or direct-to-vendor export from every instance |
| OT005 | medium | No sampling strategy at high volume, or head sampling that drops error traces needed for debugging |
| OT006 | medium | Collector without memory_limiter and batching; no queue/retry on exporters |
| OT007 | medium | Missing `service.name` / environment; instances indistinguishable |
| OT008 | low | Deprecated attribute names mixed with stable ones in the same backend |
| OT009 | low | Logs not correlated with trace and span IDs |

## Output

Instrumentation code and configuration per service, propagation design across HTTP and messaging, Collector config with
redaction and sampling, exporter setup for the chosen backend, lint findings, and a cost estimate driver list.

## Scripts

```bash
python scripts/otel_collector_lint.py otel-collector.yaml
python scripts/otel_collector_lint.py collector-dev.yaml --allow-debug --json
```
Codes OTL001-OTL008 (undefined/unused components, batching, memory_limiter order, debug/logging exporters, insecure TLS
to remote endpoints, no sampling, unredacted sensitive attributes). Exit codes: 0 no high/medium findings, 1 findings,
2 unreadable YAML. It reads values literally (no `${env:...}` expansion) and does not support anchors.

## Additional Resources

| File | Content |
|------|---------|
| [sdk-setup.md](references/sdk-setup.md) | Python (FastAPI native and SDK), Node.js, Go and Java setup, environment variables, manual spans, queue propagation, log correlation, Azure Monitor distro |
| [collector-and-sampling.md](references/collector-and-sampling.md) | Collector agent/gateway topologies, a production config, redaction, head vs tail sampling, exporters for Azure Monitor, Tempo, Jaeger and vendors, cost controls |
