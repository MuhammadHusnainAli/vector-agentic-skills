# Container Apps: CI/CD, releases and operations

## GitHub Actions with OIDC (no stored secrets)

One-time setup: an Entra app registration (or user-assigned identity) with a federated credential for
`repo:<org>/<repo>:environment:production`, and roles **Container Apps Contributor** on the app's resource group plus
**AcrPush** on the registry. Store only the IDs as repository variables. Full federation steps:
[azure-identity-rbac-designer](../../azure-identity-rbac-designer/SKILL.md) and
[azure-functions-cicd-pipeline](../../azure-functions-cicd-pipeline/SKILL.md) (same OIDC pattern).

```yaml
name: deploy-orders-api
on:
  push:
    branches: [main]

permissions:
  id-token: write      # required for OIDC
  contents: read

jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: production
    steps:
      - uses: actions/checkout@v4

      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}

      - uses: azure/container-apps-deploy-action@v1
        with:
          appSourcePath: ${{ github.workspace }}
          acrName: acrordersprod
          containerAppName: orders-api
          resourceGroup: rg-orders-prod
          imageToBuild: acrordersprod.azurecr.io/orders-api:${{ github.sha }}
```

The action builds with the Dockerfile in `appSourcePath` (or from source with Oryx/buildpacks if there is none), pushes to
`acrName` using the `azure/login` credentials, and updates the app, creating a revision. To deploy a prebuilt image, pass
`imageToDeploy` instead of `appSourcePath`. To apply a full template, pass `yamlConfigPath`.

Pin actions to a major version at least (`@v2`, `@v1`); security-sensitive repos pin to a commit SHA.

## Azure Pipelines

Create an Azure Resource Manager service connection with **workload identity federation** (the default for new
connections), scoped to the resource group.

```yaml
trigger:
  branches:
    include: [main]

pool:
  vmImage: ubuntu-latest

steps:
  - task: AzureContainerApps@1
    inputs:
      azureSubscription: sc-orders-prod          # service connection name
      appSourcePath: $(Build.SourcesDirectory)
      acrName: acrordersprod
      containerAppName: orders-api
      resourceGroup: rg-orders-prod
      imageToBuild: acrordersprod.azurecr.io/orders-api:$(Build.SourceVersion)
```

Use an `environment:` with approvals in a deployment job for production stages.

## Release strategies

| Strategy | Setup | Rollback |
|----------|-------|----------|
| Rolling (default) | Single revision mode. The new revision gets traffic once its replicas are ready (readiness probe matters) | `az containerapp update --image <previous tag>` |
| Blue-green | Multiple revision mode, `--revision-suffix <sha>`, labels `blue`/`green`; test the label URL, then move 100% | Move traffic back to the old revision |
| Canary | Multiple mode, `traffic set --revision-weight new=10 old=90`, watch error rate, then increase | Weight back to 0 |

```bash
az containerapp revision set-mode -g $RG -n $APP --mode multiple
az containerapp update -g $RG -n $APP --image $ACR.azurecr.io/$APP:$TAG --revision-suffix $TAG
az containerapp revision label add -g $RG -n $APP --label green --revision $APP--$TAG
# test https://<app>---green.<env-domain>.<region>.azurecontainerapps.io
az containerapp ingress traffic set -g $RG -n $APP --revision-weight $APP--$TAG=10 $APP--$OLD=90
az containerapp ingress traffic set -g $RG -n $APP --label-weight green=100 blue=0
az containerapp revision list -g $RG -n $APP -o table
```

In multiple revision mode, deactivate old revisions when done (`az containerapp revision deactivate`); active revisions
with replicas cost money. Database schema changes must stay backward compatible while two revisions serve traffic.

## Logs and diagnostics

```bash
az containerapp logs show -g $RG -n $APP --follow --tail 50              # console (stdout/stderr)
az containerapp logs show -g $RG -n $APP --type system --tail 50         # platform events: pulls, probes, scaling
az containerapp revision list -g $RG -n $APP --query "[].{name:name, active:properties.active, health:properties.healthState, replicas:properties.replicas}" -o table
az containerapp exec -g $RG -n $APP --command sh                         # shell into a replica
```

Log Analytics tables: `ContainerAppConsoleLogs_CL` (app output) and `ContainerAppSystemLogs_CL` (platform). When the
environment uses Azure Monitor diagnostic settings instead, the tables are `ContainerAppConsoleLogs` and
`ContainerAppSystemLogs`. Queries and alerts: [azure-monitor-observability](../../azure-monitor-observability/SKILL.md).

```kusto
ContainerAppSystemLogs_CL
| where ContainerAppName_s == "orders-api" and TimeGenerated > ago(1h)
| project TimeGenerated, RevisionName_s, Reason_s, Log_s
| order by TimeGenerated desc
```

## Troubleshooting

| Symptom | Usual cause | Fix |
|---------|-------------|-----|
| Revision stuck "Activating" / "Provisioning failed" | Image pull denied (identity lacks AcrPull, or propagation delay) or wrong image name | Check system logs for `ImagePullBackOff`; verify `registries[].identity` and the role |
| Revision "Unhealthy", restarts | Startup/liveness probe fails: wrong port or path, app slower than `failureThreshold x periodSeconds` | Raise the startup probe budget; make liveness cheap |
| 404 "This Container App is stopped or does not exist" | Ingress disabled, or traffic weight 0 on all active revisions | `az containerapp ingress show`; fix traffic |
| 502/503 under load | Too few replicas, HTTP concurrency too high per replica, app blocking the event loop | Lower `concurrentRequests`, raise `maxReplicas`, profile the app |
| 421 Misdirected Request from an MCP server | Host allowlist (FastAPI `app.mcp()` / MCP SDK) doesn't include the public hostname | Set `FASTAPI_PUBLIC_URL` or `allowed_hosts` |
| Redirects to `http://` | Proxy headers not trusted | `fastapi run --proxy-headers --forwarded-allow-ips "*"` |
| First request slow | `minReplicas: 0` | `minReplicas: 1` for user-facing apps |
| Key Vault secret not resolved | Identity lacks Key Vault Secrets User, or vault firewall blocks the environment | Role assignment; private endpoint or trusted access |
