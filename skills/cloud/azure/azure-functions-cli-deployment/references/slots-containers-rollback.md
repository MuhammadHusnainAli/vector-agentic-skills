# Slots, Containers and Rollback

## Deployment slots (Premium and Dedicated only)

Flex Consumption has no slots (rolling updates are in preview); Linux Consumption allows one extra slot but is legacy.
Premium (EP1-EP3) and Dedicated plans support slots.

```bash
az functionapp deployment slot create -g rg-orders-prod -n func-orders-prod --slot staging --configuration-source func-orders-prod
az functionapp config appsettings set -g rg-orders-prod -n func-orders-prod --slot staging \
  --slot-settings "ENVIRONMENT=staging"                     # sticky: stays with the slot on swap
func azure functionapp publish func-orders-prod --slot staging
curl -fsS https://func-orders-prod-staging.azurewebsites.net/api/health

# Swap with preview: apply production settings to staging, warm up, then complete
az functionapp deployment slot swap -g rg-orders-prod -n func-orders-prod --slot staging --action preview
az functionapp deployment slot swap -g rg-orders-prod -n func-orders-prod --slot staging --action swap
# Abort instead:                       ... --action reset
```

Rules:
- Non-HTTP triggers (queues, Service Bus, timers) run in every slot. Stop the staging slot after the swap, or disable
  functions there with sticky `AzureWebJobs.<FunctionName>.Disabled=true`, so staging doesn't consume production messages.
- Mark connection settings that differ per slot as slot settings.
- Each slot has its own identity when system-assigned; grant roles to both or use a user-assigned identity.

## Functions on Azure Container Apps

```bash
func init --docker-only                      # Dockerfile based on mcr.microsoft.com/azure-functions/python:4-python3.13
docker build -t crordersprod.azurecr.io/orders-func:1.0.0 .
az acr login --name crordersprod && docker push crordersprod.azurecr.io/orders-func:1.0.0

az functionapp create --name func-orders-aca --resource-group rg-orders-prod --storage-account stordersprod \
  --environment cae-orders-prod --workload-profile-name Consumption \
  --image crordersprod.azurecr.io/orders-func:1.0.0 --registry-server crordersprod.azurecr.io \
  --assign-identity "$IDENTITY_ID" --functions-version 4 --runtime python

# Core Tools alternative (builds and pushes for you)
func azurecontainerapps deploy --name func-orders-aca --environment cae-orders-prod \
  --storage-account stordersprod --resource-group rg-orders-prod \
  --image-name orders-func:1.0.0 --registry-server crordersprod.azurecr.io
```

- The Functions runtime runs inside Container Apps and scales with KEDA from your triggers.
- Give the identity `AcrPull` on the registry; pin images by tag or digest, never `latest`.
- Update: `az functionapp config container set --image ...:1.0.1`.

## Rollback

| Hosting | Rollback | Prepare in advance |
|---------|----------|--------------------|
| Flex Consumption | Redeploy the previous package (`config-zip --src app-1.4.2.zip`) | Keep versioned packages (CI artifacts, storage container) |
| Premium/Dedicated | Swap back (`slot swap --slot staging`) | Swap, don't deploy straight to production |
| Container Apps | Point back to the previous image tag / revision | Immutable tags, multiple-revision mode |
| azd | `git checkout <tag> && azd deploy` | Tag releases |

Database or schema changes must be backward compatible for one release so rollback doesn't break data access.

## Troubleshooting

| Check | Command |
|-------|---------|
| Functions loaded | `az functionapp function list -g rg -n app --query "[].name" -o tsv` |
| Live logs | `func azure functionapp logstream app` (Flex: use Application Insights Live Metrics) |
| Host errors | App Insights `traces` where `severityLevel >= 3` and `customDimensions.Category startswith "Host"` |
| Deployment history | `az functionapp log deployment list -g rg -n app` (then `az functionapp log deployment show`) |
| Settings in effect | `az functionapp config appsettings list -g rg -n app -o table` |
| Identity roles | `az role assignment list --assignee <principalId> --all -o table` |
| Restart | `az functionapp restart -g rg -n app` |

Common failures:

| Error | Meaning | Fix |
|-------|---------|-----|
| `Azure Functions Runtime is unreachable` | Host can't reach `AzureWebJobsStorage` | Fix storage settings/roles, network rules or private endpoints |
| `Microsoft.Azure.WebJobs.Script: Worker failed to load function` | Import error in Python code | Check traces for the traceback; pin dependency versions |
| `Kudu: Remote build failed` | pip failure on the server | Check `requirements.txt`, `PIP_EXTRA_INDEX_URL`, native deps |
| `The deployment storage account ... unauthorized` | Deployment identity lacks blob data role | Assign Storage Blob Data Contributor or Owner |
| `Error: Flex Consumption does not support slots` | Slot command against Flex | Use Premium, or blue/green with two apps behind Front Door |

Cold starts and warm-up: [serverless-cold-start-optimizer](../../../../programming/backend-apis/serverless-cold-start-optimizer/SKILL.md).
Monitoring and alerts: [azure-monitor-observability](../../azure-monitor-observability/SKILL.md).
