# Azure Monitor Setup by Platform

Verify flag names with `az monitor ... --help` before scripting. The commands below match the current `az` CLI with
the `application-insights` extension (`az extension add --name application-insights`).

## Provision: workspace + Application Insights

```bash
RG=rg-orders-prod LOC=westeurope
az monitor log-analytics workspace create -g $RG -n log-orders-prod -l $LOC --retention-time 30
WS_ID=$(az monitor log-analytics workspace show -g $RG -n log-orders-prod --query id -o tsv)
az monitor app-insights component create -g $RG -a appi-orders-prod -l $LOC --workspace "$WS_ID" --kind web
CONN=$(az monitor app-insights component show -g $RG -a appi-orders-prod --query connectionString -o tsv)
```

Bicep equivalent (use Azure Verified Modules where you can):

```bicep
resource law 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: 'log-orders-${env}'
  location: location
  properties: { retentionInDays: 30, sku: { name: 'PerGB2018' } }
}

resource appi 'Microsoft.Insights/components@2020-02-02' = {
  name: 'appi-orders-${env}'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: law.id
    DisableLocalAuth: true          // require Entra ID ingestion; grant Monitoring Metrics Publisher to the app identity
  }
}

output appInsightsConnectionString string = appi.properties.ConnectionString   // not a secret, but treat as config
```

With `DisableLocalAuth: true`, assign **Monitoring Metrics Publisher** on the App Insights resource to the app's
managed identity ([azure-identity-rbac-designer](../../azure-identity-rbac-designer/SKILL.md)).

## Python apps: Azure Monitor OpenTelemetry Distro

```bash
pip install azure-monitor-opentelemetry azure-identity
```

```python
# call once at startup, before the app handles traffic
import os

from azure.identity import ManagedIdentityCredential
from azure.monitor.opentelemetry import configure_azure_monitor

configure_azure_monitor(
    connection_string=os.environ["APPLICATIONINSIGHTS_CONNECTION_STRING"],
    credential=ManagedIdentityCredential(client_id=os.environ.get("AZURE_CLIENT_ID")),  # only with Entra ingestion
    enable_live_metrics=True,
)
```

- Set `OTEL_SERVICE_NAME` (it becomes `cloud_RoleName`) and `OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=prod`.
- Sampling: set `OTEL_TRACES_SAMPLER=microsoft.rate_limited` with `OTEL_TRACES_SAMPLER_ARG=5` (traces per second), or
  use a fixed-percentage sampler. Check the distro docs for the sampler names your version supports.
- Python logs flow through the `logging` module. Set the level on the logger you want exported
  (`logging.getLogger("app").setLevel(logging.INFO)`).

## FastAPI

FastAPI 0.142+ emits server spans through whatever providers exist. With the distro configured as above, leave
`FASTAPI_OTEL_AUTO_CONFIGURE` unset and remove `FastAPIInstrumentor`. Exclude health routes with
`FastAPI(telemetry={"exclude": lambda scope: scope["path"].startswith("/health")})`. App-side details:
[fastapi-deployment-observability](../../../../programming/fastapi/fastapi-deployment-observability/SKILL.md).

## Azure Functions

The connection string setting turns on integration:

```bash
az functionapp config appsettings set -g $RG -n func-orders-prod \
  --settings "APPLICATIONINSIGHTS_CONNECTION_STRING=$CONN"
# with Entra ingestion and a user-assigned identity:
az functionapp config appsettings set -g $RG -n func-orders-prod \
  --settings "APPLICATIONINSIGHTS_AUTHENTICATION_STRING=ClientId=<uami-client-id>;Authorization=AAD"
```

`host.json` controls host telemetry volume:

```json
{
  "version": "2.0",
  "logging": {
    "logLevel": { "default": "Warning", "Function": "Information", "Host.Results": "Information" },
    "applicationInsights": {
      "samplingSettings": { "isEnabled": true, "maxTelemetryItemsPerSecond": 20, "excludedTypes": "Request;Exception" }
    }
  }
}
```

For OpenTelemetry output from the host, add `"telemetryMode": "OpenTelemetry"` at the top level of `host.json` and
configure the distro in your Python code. Confirm current support for your plan and language on the "OpenTelemetry
with Azure Functions" docs page. More on Functions: [azure-functions-app-developer](../../azure-functions-app-developer/SKILL.md).

## Container Apps

- Environment logs go to the workspace set on the Container Apps environment (`ContainerAppConsoleLogs_CL`,
  `ContainerAppSystemLogs_CL`, or the non-`_CL` tables with the newer schema). Stream them live with
  `az containerapp logs show -n <app> -g <rg> --follow`.
- App telemetry: the distro in the container with the connection string as a secret-backed environment variable, or
  the environment's managed OpenTelemetry agent with an App Insights destination where available.
- Deployment details: [azure-container-apps-deployer](../../azure-container-apps-deployer/SKILL.md).

## App Service

- Python apps: use the distro in code (preferred), or turn on the portal's auto-instrumentation where it supports your
  stack. Don't do both.
- `az webapp log tail` for the log stream. Send AppServiceHTTPLogs, AppServiceConsoleLogs and AppServiceAppLogs to the
  workspace with a diagnostic setting.
- Deployment details: [azure-app-service-deployer](../../azure-app-service-deployer/SKILL.md).

## Diagnostic settings for platform resources

```bash
az monitor diagnostic-settings create --name to-law --resource <resource-id> --workspace "$WS_ID" \
  --logs '[{"categoryGroup":"allLogs","enabled":true}]' --metrics '[{"category":"AllMetrics","enabled":true}]'
```

Apply this to Key Vault (audit events), Service Bus, Event Hubs, Storage (per service: blob/queue/table), Azure SQL
and PostgreSQL. In PowerShell, use single quotes around the JSON, or a here-string.

## Cost controls

| Lever | Where | Guidance |
|-------|-------|----------|
| Sampling | app (distro sampler) / host.json | Keep requests and exceptions at higher rates than traces and dependencies |
| Drop probe noise | app telemetry exclude, Functions log levels | Health checks can be the largest share of requests |
| Table plans | workspace table settings | Basic/Auxiliary for verbose, rarely queried tables (cheaper ingestion, limited queries) |
| Retention | per table | 30-90 days interactive, archive beyond that if compliance needs it |
| Daily cap | App Insights / workspace | Safety net with an alert at 80%. Hitting it means losing data |
| Commitment tiers | workspace | Above roughly 100 GB/day, check pricing for a tier |

Watch ingestion weekly with the usage query in [kql-and-alerts.md](kql-and-alerts.md).
