# Configuration and Identity

## host.json

```json
{
  "version": "2.0",
  "extensionBundle": {
    "id": "Microsoft.Azure.Functions.ExtensionBundle",
    "version": "[4.0.0, 5.0.0)"
  },
  "functionTimeout": "00:10:00",
  "logging": {
    "logLevel": { "default": "Information", "Host.Results": "Error", "Function": "Information" },
    "applicationInsights": {
      "samplingSettings": { "isEnabled": true, "excludedTypes": "Request;Exception" }
    }
  },
  "extensions": {
    "http": { "routePrefix": "api" },
    "serviceBus": { "maxConcurrentCalls": 16, "autoCompleteMessages": true },
    "queues": { "batchSize": 16, "maxDequeueCount": 5 }
  }
}
```

| Setting | Guidance |
|---------|----------|
| `version` | Always `"2.0"` (Functions runtime 4.x) |
| `extensionBundle.version` | `[4.0.0, 5.0.0)` (or `[4.*, 5.0.0)`); bundles v2/v3 are retired. Preview bundle only in non-prod |
| `functionTimeout` | Default 30 min on Flex/Premium/Dedicated (unbounded max, `-1`), 5 min (max 10) on Consumption. HTTP still caps at 230 s |
| `logging.applicationInsights.samplingSettings` | Keep sampling on, exclude `Request;Exception` so failures are never sampled out |
| `extensions.http.routePrefix` | `""` for ASGI/WSGI apps (FastAPI) so routes match the framework's paths |
| Trigger concurrency | `serviceBus.maxConcurrentCalls`, `queues.batchSize`, `eventHubs.maxEventBatchSize`; size to downstream capacity |

## local.settings.json (local only)

```json
{
  "IsEncrypted": false,
  "Values": {
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "ServiceBus__fullyQualifiedNamespace": "sb-orders-dev.servicebus.windows.net",
    "Storage__accountName": "stordersdev001"
  },
  "Host": { "CORS": "http://localhost:5173" }
}
```

- Add it to `.gitignore` and `.funcignore`. It is never deployed; app settings in Azure are separate.
- Locally, identity-based connections use your `az login` (DefaultAzureCredential chain). Grant your user the same data
  roles the app identity gets in dev.
- `func azure functionapp fetch-app-settings <app>` pulls settings down (encrypted); avoid copying prod secrets locally.

## App settings that matter for Python

| Setting | Purpose |
|---------|---------|
| `FUNCTIONS_WORKER_RUNTIME=python` | Set automatically by create commands (not used on Flex: runtime is site config) |
| `AzureWebJobsStorage__accountName` | Identity-based host storage (instead of `AzureWebJobsStorage` connection string) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | Telemetry target (connection string is not a secret; contains no key for auth when combined with Entra auth) |
| `APPLICATIONINSIGHTS_AUTHENTICATION_STRING=Authorization=AAD` | Entra-authenticated telemetry; grant `Monitoring Metrics Publisher` on the App Insights resource (for user-assigned add `;ClientId=<id>`) |
| `PYTHON_ISOLATE_WORKER_DEPENDENCIES=1` | Isolate your `protobuf`/`grpcio` versions from the worker's (default on 3.13+) |
| `PIP_EXTRA_INDEX_URL` | Private package feed during remote build |
| `PYTHON_ENABLE_INIT_INDEXING` | Faster indexing for older Python versions (default behaviour on 3.13+) |

Flex Consumption deprecates several classic settings (`WEBSITE_RUN_FROM_PACKAGE`, `FUNCTIONS_EXTENSION_VERSION`,
`WEBSITE_CONTENTAZUREFILECONNECTIONSTRING`, `FUNCTIONS_WORKER_RUNTIME`, ...); they move to site properties. Don't set them
in IaC for Flex apps.

## Identity-based connections

Pattern: `<CONNECTION_NAME>__<property>`. With a user-assigned identity also set `<NAME>__credential=managedidentity`
and `<NAME>__clientId=<client-id>`.

| Service | Setting | Role for a trigger | Role for an output binding |
|---------|---------|--------------------|----------------------------|
| Host storage (`AzureWebJobsStorage`) | `AzureWebJobsStorage__accountName` | Storage Blob Data Owner (+ Queue Data Contributor for blob triggers/Durable, Table Data Contributor for some features) | — |
| Blob | `Storage__serviceUri` or `Storage__accountName` | Storage Blob Data Owner (trigger needs receipts) | Storage Blob Data Contributor |
| Queue | `Storage__queueServiceUri` or `Storage__accountName` | Storage Queue Data Reader + Storage Queue Data Message Processor | Storage Queue Data Contributor + Message Sender |
| Service Bus | `ServiceBus__fullyQualifiedNamespace` | Azure Service Bus Data Receiver (Owner if you manage entities) | Azure Service Bus Data Sender |
| Event Hubs | `EventHub__fullyQualifiedNamespace` | Azure Event Hubs Data Receiver | Azure Event Hubs Data Sender |
| Cosmos DB | `Cosmos__accountEndpoint` | Cosmos DB Built-in Data Contributor (SQL role, assigned with `az cosmosdb sql role assignment create`) | same |
| Event Grid (output) | `EventGrid__topicEndpointUri` | — | EventGrid Data Sender |

Role assignment example:

```bash
PRINCIPAL_ID=$(az functionapp identity show -g rg-orders-prod -n func-orders-prod --query principalId -o tsv)
SB_ID=$(az servicebus namespace show -g rg-orders-prod -n sb-orders-prod --query id -o tsv)
az role assignment create --assignee-object-id "$PRINCIPAL_ID" --assignee-principal-type ServicePrincipal \
  --role "Azure Service Bus Data Receiver" --scope "$SB_ID"
```

Role design beyond Functions: [azure-identity-rbac-designer](../../azure-identity-rbac-designer/SKILL.md).

## Key Vault references

When a secret truly exists (third-party API key), store it in Key Vault and reference it:

```
PaymentsApiKey = @Microsoft.KeyVault(SecretUri=https://kv-orders-prod.vault.azure.net/secrets/payments-api-key/)
```

- Omit the version to pick up rotations (refreshed within 24 h, or on restart / config change).
- The app identity needs `Key Vault Secrets User` on the vault (RBAC mode). With a user-assigned identity set the site
  property `keyVaultReferenceIdentity`.
- Check status in the portal (Environment variables > Key Vault reference status) or
  `az functionapp config appsettings list` (unresolved references show the literal string).

## Settings per environment

Keep non-secret settings in IaC parameters per environment (`main.dev.bicepparam`, `main.prod.bicepparam`); secrets in Key
Vault; nothing environment-specific in code. With Premium/Dedicated slots, mark environment-specific settings
slot-sticky (`--slot-settings`).
