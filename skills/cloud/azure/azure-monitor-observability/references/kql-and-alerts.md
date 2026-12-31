# KQL and Alerts for Azure Monitor

## Classic vs workspace names

| Classic (App Insights Logs blade) | Workspace (Log Analytics) | Key column changes |
|-----------------------------------|---------------------------|--------------------|
| `requests` | `AppRequests` | `timestamp` -> `TimeGenerated`, `duration` -> `DurationMs`, `resultCode` -> `ResultCode`, `success` -> `Success`, `name` -> `Name` |
| `dependencies` | `AppDependencies` | `target` -> `Target`, `type` -> `DependencyType`, `data` -> `Data` |
| `exceptions` | `AppExceptions` | `type` -> `ExceptionType`, `outerMessage` -> `OuterMessage` |
| `traces` | `AppTraces` | `message` -> `Message`, `severityLevel` -> `SeverityLevel` |
| `customEvents` / `customMetrics` | `AppEvents` / `AppMetrics` | |
| `availabilityResults` | `AppAvailabilityResults` | `location` -> `Location` |
| `cloud_RoleName`, `operation_Id`, `operation_Name` | `AppRoleName`, `OperationId`, `OperationName` | |

Classic `duration` is in milliseconds as a real number, and workspace `DurationMs` is the same value.
`scripts/kql_builder.py` writes either form.

## Everyday patterns

Slowest operations with traffic weight:

```kusto
AppRequests
| where TimeGenerated > ago(1h) and AppRoleName == 'orders-api'
| summarize n = count(), p95 = percentile(DurationMs, 95), total_ms = sum(DurationMs) by OperationName
| order by total_ms desc
```

Which dependency makes a route slow:

```kusto
let slow = AppRequests
  | where TimeGenerated > ago(1h) and OperationName == 'GET /v1/orders/{order_id}' and DurationMs > 500
  | project OperationId;
AppDependencies
| where TimeGenerated > ago(1h) and OperationId in (slow)
| summarize calls = count(), p95 = percentile(DurationMs, 95) by Target, Name
| order by p95 desc
```

Exceptions after a deploy (compare windows):

```kusto
AppExceptions
| where TimeGenerated > ago(2h)
| summarize before = countif(TimeGenerated < datetime(2026-12-31T10:00:00Z)),
            after  = countif(TimeGenerated >= datetime(2026-12-31T10:00:00Z)) by ExceptionType
| where after > before * 2
```

Logs for one request (trace correlation):

```kusto
union AppRequests, AppDependencies, AppExceptions, AppTraces
| where OperationId == '<trace id>'
| project TimeGenerated, Type, OperationName, Name, Message, DurationMs, Success
| order by TimeGenerated asc
```

Service Bus/Functions backlog signal (platform metrics, workspace `AzureMetrics` when diagnostic settings send metrics):

```kusto
AzureMetrics
| where ResourceProvider == 'MICROSOFT.SERVICEBUS' and MetricName in ('ActiveMessages', 'DeadletteredMessages')
| summarize value = max(Maximum) by bin(TimeGenerated, 5m), MetricName, Resource
```

## SLO burn-rate alert (log search alert)

Availability SLO 99.9% means an error budget of 0.1%. A burn rate of 14.4 over 1 hour spends 2% of a 30-day budget.

```kusto
let slo = 0.999;
AppRequests
| where TimeGenerated > ago(1h) and AppRoleName == 'orders-api' and Name !startswith 'GET /health'
| summarize total = count(), bad = countif(Success == false and toint(ResultCode) >= 500)
| extend burn = (todouble(bad) / total) / (1 - slo)
| where total > 100 and burn > 14.4
```

Create it with the CLI (check `az monitor scheduled-query create --help` for the current syntax):

```bash
az monitor scheduled-query create -g $RG -n slo-burn-orders-1h --scopes "$APPI_ID" \
  --condition "count 'BurnQuery' > 0" --condition-query BurnQuery="<the KQL above>" \
  --evaluation-frequency 5m --window-size 1h --severity 1 --action-groups "$AG_ID" \
  --description "Orders API burning error budget 14x. Runbook: https://wiki/runbooks/orders-slo"
```

Pair it with a slower alert (6 h window, burn > 6, severity 2) to catch slow leaks.

## Metric alerts (cheap and fast)

| Resource | Metric | Example condition |
|----------|--------|------------------|
| App Insights | `requests/failed` or a log-based metric | > 5% of `requests/count` over 5 min |
| Function App / App Service | `Http5xx`, `HttpResponseTime` (App Service) | 5xx > 10 in 5 min |
| Container Apps | `Requests` by status, `RestartCount`, `UsageNanoCores` | restarts > 3 in 15 min |
| Service Bus | `DeadletteredMessages`, `ActiveMessages` | DLQ > 0, backlog rising for 15 min |
| Azure SQL / PostgreSQL | `cpu_percent`, `connections_failed`, `storage_percent` | CPU > 80% for 15 min |

```bash
az monitor action-group create -g $RG -n ag-orders-oncall --short-name orders \
  --action email oncall oncall@example.com
az monitor metrics alert create -g $RG -n func-5xx --scopes "$FUNC_ID" \
  --condition "total Http5xx > 10" --window-size 5m --evaluation-frequency 1m --action "$AG_ID" --severity 2
```

## Availability tests

Use Standard tests (multi-region HTTP checks with SSL expiry and header checks) against `/health/ready` or a cheap real
read. Five locations at a 5-minute frequency is a sensible default. Alert when 2 or more locations fail.

## Usage and cost queries

```kusto
Usage
| where TimeGenerated > ago(30d) and IsBillable == true
| summarize GB = sum(Quantity) / 1024 by DataType
| order by GB desc
```

```kusto
AppRequests
| where TimeGenerated > ago(1d)
| summarize n = count() by Name
| top 10 by n          // health probes at the top? exclude them at the source
```

## Workbooks and dashboards

- Build the service workbook from saved queries: golden signals per route, dependency health, exceptions, deploy
  markers from `AzureActivity`.
- Export workbooks as ARM/Bicep (`Microsoft.Insights/workbooks`) and keep them next to the service's IaC
  ([azure-bicep-iac-writer](../../azure-bicep-iac-writer/SKILL.md)).
