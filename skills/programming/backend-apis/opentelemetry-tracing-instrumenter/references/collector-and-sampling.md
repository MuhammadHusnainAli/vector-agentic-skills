# Collector and Sampling

## Topologies

| Topology | Use |
|----------|-----|
| Agent (DaemonSet per node or sidecar) | Receives from local apps, adds host/k8s metadata (`k8sattributes`, `resourcedetection`), forwards OTLP to a gateway |
| Gateway (Deployment behind a load balancer) | Central redaction, tail sampling, routing to backends, credentials for vendors live here only |
| Direct SDK -> vendor | Small setups only; every service holds vendor credentials and can't be centrally redacted or sampled |

Tail sampling needs all spans of a trace on one gateway instance: put a `loadbalancing` exporter (routing by trace ID)
in the agent tier, or in a first gateway tier, in front of the sampling tier.

## Production gateway config

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

receivers:
  otlp:
    protocols:
      grpc: {endpoint: 0.0.0.0:4317}
      http: {endpoint: 0.0.0.0:4318}

processors:
  memory_limiter:                 # first: refuses data before the process runs out of memory
    check_interval: 1s
    limit_percentage: 80
    spike_limit_percentage: 20
  attributes/pii:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: hash
  redaction:                      # optional allow-list mode: drop attributes not explicitly allowed, mask patterns
    allow_all_keys: true
    blocked_values: ["[0-9]{13,16}"]       # card-number-like values
  tail_sampling:
    decision_wait: 10s
    num_traces: 100000
    policies:
      - {name: errors, type: status_code, status_code: {status_codes: [ERROR]}}
      - {name: slow, type: latency, latency: {threshold_ms: 1000}}
      - {name: baseline, type: probabilistic, probabilistic: {sampling_percentage: 10}}
  batch:
    send_batch_size: 8192
    timeout: 5s

exporters:
  otlp/tempo:
    endpoint: tempo-distributor.observability.svc:4317
    tls: {ca_file: /etc/otel/ca.pem}
    sending_queue: {enabled: true, queue_size: 5000}
    retry_on_failure: {enabled: true, max_elapsed_time: 300s}

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/pii, redaction, tail_sampling, batch]
      exporters: [otlp/tempo]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/tempo]
  telemetry:
    metrics:
      level: normal               # scrape the collector's own metrics: refused/dropped spans, queue size
```

Recent Collector releases can also batch inside exporters (`sending_queue` with `batch` settings); either the batch
processor or exporter batching is fine, but have one. The `logging` exporter was removed: use `debug` in development
pipelines only.

Use `otelcol-contrib` (or a custom build with the OpenTelemetry Collector Builder) when you need contrib components such
as `tail_sampling`, `k8sattributes`, `redaction` or vendor exporters; build a minimal distribution for production.

## Sampling

| Strategy | Where | Pros | Cons |
|----------|-------|------|------|
| `parentbased_always_on` | SDK | Complete traces | Full cost |
| `parentbased_traceidratio` (e.g. 0.1) | SDK | Cheap, consistent across services (trace-ID based) | Drops 90% of errors too |
| Tail sampling (errors + slow + % baseline) | Collector gateway | Keeps what matters | Memory for `decision_wait`, needs trace-aware load balancing |
| Probabilistic sampler processor | Collector | Simple volume cut | Same blindness as head sampling |

Typical: SDKs at 100% (or a generous ratio) to the gateway, tail sampling at the gateway; metrics are never sampled, so
RED dashboards stay accurate. Record the sampling rate so backends can extrapolate counts.

## Exporters

| Backend | Exporter |
|---------|----------|
| Azure Monitor / Application Insights | `azuremonitor` exporter (contrib) with the connection string, or the Azure Monitor OpenTelemetry Distro in apps |
| Grafana Tempo / Mimir / Loki | `otlp` / `otlphttp` |
| Jaeger | `otlp` (Jaeger accepts OTLP natively; the old Jaeger exporter is gone) |
| Honeycomb, New Relic, Dynatrace, Elastic, Lightstep | `otlp`/`otlphttp` with an API-key header |
| Datadog | `datadog` exporter (contrib) or OTLP ingest in the Datadog Agent |
| Prometheus | `prometheus` (pull) or `prometheusremotewrite` exporter for metrics |

## Cost controls

| Lever | Effect |
|-------|--------|
| Tail sampling and baseline percentage | Biggest lever for traces |
| Drop health checks, static assets and noisy spans (`filter` processor) | Removes waste |
| `operation_spans: False` in FastAPI, disable fs/dns instrumentations in Node | Fewer spans per request |
| Attribute limits (`OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT`, `OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT`) | Caps large values (SQL text, payloads) |
| Metrics instead of span-derived counts (`spanmetrics` connector) | Accurate RED metrics after sampling |
| Retention tiers in the backend | Short for raw spans, longer for metrics |

Watch the Collector's own metrics (`otelcol_receiver_refused_spans`, `otelcol_exporter_send_failed_spans`,
`otelcol_exporter_queue_size`) and alert on drops.
