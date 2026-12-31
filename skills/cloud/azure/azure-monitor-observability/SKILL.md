---
name: azure-monitor-observability
description: "Monitor Azure workloads end to end with Azure Monitor: workspace-based Application Insights and Log Analytics, the Azure Monitor OpenTelemetry Distro for Python (configure_azure_monitor, APPLICATIONINSIGHTS_CONNECTION_STRING, Entra ID authenticated ingestion), FastAPI's native OpenTelemetry without double instrumentation, Azure Functions telemetry (host.json sampling, OpenTelemetry mode), Container Apps and App Service logs, KQL for requests, dependencies, exceptions and traces in both classic and workspace table names, alerts with action groups, workbooks, availability tests, distributed tracing across services, SLO burn-rate alerts, and cost controls (sampling, daily caps, retention, Basic logs). Ships a KQL generator for error rate, latency percentiles, top exceptions, slow dependencies, failures by operation, Functions cold starts, availability and end-to-end transaction lookups. Use when adding monitoring to an Azure app, writing KQL, setting up alerts or dashboards, or cutting Application Insights cost."
metadata:
  category: cloud
  subcategory: azure
  version: "1.0.0"
---

# Azure Monitor Observability

On Azure, a deploy that "works" can still leave you blind. The Function App never got a connection string. Two
OpenTelemetry setups send every span twice and double the bill. The alert fires on a single exception at 3 a.m.
while a slow database goes unnoticed. This skill sets up Azure Monitor the current way: a workspace-based Application
Insights resource, OpenTelemetry everywhere, KQL you can paste and run, and alerts tied to user-facing symptoms and
budgets.

## Trigger Conditions

Activate this skill when the user:
- Adds Application Insights or OpenTelemetry to a Python (FastAPI, Functions) or other Azure app
- Writes or debugs KQL against Application Insights or Log Analytics
- Sets up alerts, action groups, dashboards, workbooks or availability tests
- Investigates missing telemetry, duplicate spans or a high Azure Monitor bill

Start from [azure-cloud-master](../azure-cloud-master/SKILL.md). App-side setup for FastAPI:
[fastapi-deployment-observability](../../../programming/fastapi/fastapi-deployment-observability/SKILL.md).
Vendor-neutral tracing: [opentelemetry-tracing-instrumenter](../../../programming/backend-apis/opentelemetry-tracing-instrumenter/SKILL.md).

## Building Blocks

| Piece | What it is | Notes |
|-------|-----------|-------|
| Log Analytics workspace | Storage and query engine for logs (KQL) | One per environment, usually per region. Retention and table plans are set here |
| Application Insights | APM resource on top of a workspace | Workspace-based only (classic resources were retired). Identified by a **connection string** (instrumentation-key-only ingestion is no longer supported) |
| Azure Monitor OpenTelemetry Distro | `azure-monitor-opentelemetry` package | One call, `configure_azure_monitor()`, sets up traces, metrics and logs plus common instrumentations |
| Diagnostic settings | Platform logs/metrics from a resource to a workspace | Needed for Key Vault, Storage, Service Bus and similar resources. Container Apps and App Service have their own log options |
| Alerts + action groups | Metric, log search and activity log alerts. Action groups notify or run automation | Prefer metric alerts (cheap, fast). Use log alerts for KQL logic |
| Workbooks / dashboards | Interactive reports over KQL and metrics | Check them in as ARM/Bicep or JSON |
| Availability tests | Standard tests from multiple regions | Ping `/health/ready` or a real read endpoint |

## Core Rules

1. **One Application Insights resource per app per environment**, all in the environment's workspace. Set
   `cloud_RoleName` (OpenTelemetry `service.name`) per service so the application map and queries split cleanly.
2. **Connection strings, not instrumentation keys.** Put `APPLICATIONINSIGHTS_CONNECTION_STRING` in app settings, from
   Key Vault or Bicep output. For locked-down environments, enable Entra ID authentication for ingestion and pass a
   managed identity credential, then disable local auth on the resource.
3. **One telemetry pipeline per process.** Use either the Azure Monitor Distro, or FastAPI's native exporter
   auto-config (`FASTAPI_OTEL_AUTO_CONFIGURE=true`) to an OTLP Collector that exports to Azure Monitor. Never both.
   Remove legacy `opencensus-ext-azure` and `FastAPIInstrumentor` once the distro covers them.
4. **Functions:** Application Insights integration is on when the connection string setting exists. Tune
   `logging.applicationInsights.samplingSettings` and log levels in `host.json`. For OpenTelemetry output, set
   `"telemetryMode": "OpenTelemetry"` in `host.json` and configure the distro in the worker. Check the current docs for
   your language worker.
5. **Sample, don't drop.** Use rate-limited or ratio sampling for traces at high volume. Keep 100% of failures where
   your sampler supports it. Never sample away metrics. Set a daily cap as a safety net, not as a budget tool.
6. **Alert on symptoms.** Alert on error-rate and latency SLO burn, availability test failures, queue age and DLQ depth,
   and saturation (CPU, memory, pool waits). Route through action groups with clear owners. Every alert needs a runbook
   link.
7. **Use the right table names.** The Logs blade on the App Insights resource uses classic names (`requests`,
   `dependencies`). The workspace uses `AppRequests`, `AppDependencies` and so on, with different column names
   (`TimeGenerated`, `DurationMs`, `Success`). `scripts/kql_builder.py --table-style` emits either.
8. **Control cost deliberately.** Set retention per table, use Basic/Auxiliary logs for verbose low-value tables, cap
   ingestion, drop health-probe telemetry at the source, and watch the `Usage` table weekly.
9. **Trace across services.** Propagate W3C `traceparent` (the default in OpenTelemetry) through HTTP and message
   headers (Service Bus application properties). Correlate logs with `operation_Id`.
10. **Infrastructure as code.** Create workspaces, App Insights, alerts, action groups and diagnostic settings in Bicep
    ([azure-bicep-iac-writer](../azure-bicep-iac-writer/SKILL.md)), not in the portal.

## Workflow

```
1. PROVISION -> workspace + workspace-based App Insights per environment (Bicep); diagnostic settings on platform resources
2. WIRE      -> connection string in app settings (Key Vault ref); Entra ingestion auth where required (references/setup-by-platform.md)
3. INSTRUMENT-> distro or native OTel (one path); service.name per app; custom spans for business operations
4. VERIFY    -> Live Metrics shows traffic; a test request appears in transaction search with its dependencies
5. QUERY     -> python scripts/kql_builder.py --query latency-percentiles --app-role <svc> ; save useful queries (references/kql-and-alerts.md)
6. ALERT     -> SLO burn-rate log alerts + metric alerts + availability tests -> action groups
7. TUNE COST -> sampling, retention, table plans, daily cap; review Usage weekly
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| AMO001 | high | App has no connection string (telemetry silently off) or uses an instrumentation key only |
| AMO002 | high | Two telemetry pipelines active (distro + FastAPI auto-config, or distro + FastAPIInstrumentor), so spans are duplicated |
| AMO003 | medium | Classic (non-workspace) Application Insights or one shared resource for all environments |
| AMO004 | medium | No sampling or caps on a high-volume app. Health probes ingested |
| AMO005 | medium | Alerts on raw exception counts with no SLO, no runbook or no action group owner |
| AMO006 | medium | Platform resources (Key Vault, Service Bus, Storage) without diagnostic settings |
| AMO007 | medium | Trace context not propagated through queues (broken end-to-end transactions) |
| AMO008 | low | Local auth left enabled on App Insights where Entra ingestion is required |
| AMO009 | low | Monitoring resources created by hand instead of in IaC |

## Output

The provisioning snippet (Bicep or az CLI), the app settings, instrumentation code for the runtime, saved KQL queries,
the alert list (signal, threshold, window, severity, action group, runbook) and cost settings. For investigations,
the KQL used, what it showed and the fix.

## Scripts

```bash
python scripts/kql_builder.py --list
python scripts/kql_builder.py --query error-rate --app-role orders-api --window 24h --bin 5m
python scripts/kql_builder.py --query slow-dependencies --table-style classic
python scripts/kql_builder.py --query trace-by-operation --operation-id 4bf92f3577b34da6a3ce929d0e0e4736
```

Paste the output into the Logs blade of the Application Insights resource (classic) or the workspace (workspace),
or run it with `az monitor log-analytics query -w <workspace-guid> --analytics-query "<kql>"`.

## Additional Resources

| File | Content |
|------|---------|
| [setup-by-platform.md](references/setup-by-platform.md) | Provisioning (CLI and Bicep), Python distro setup, FastAPI, Functions host.json and OpenTelemetry mode, Container Apps, App Service, Entra ingestion auth, sampling and cost settings |
| [kql-and-alerts.md](references/kql-and-alerts.md) | Classic vs workspace table and column mapping, KQL patterns, end-to-end transaction queries, SLO burn-rate alerts, metric alerts, action groups, availability tests, usage and cost queries |
