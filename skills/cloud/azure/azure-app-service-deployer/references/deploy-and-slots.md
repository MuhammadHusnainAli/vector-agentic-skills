# App Service: provisioning, deployment and slots

Commands checked against the App Service docs (Dec 2026). Bash syntax; PowerShell needs different quoting for JSON
arguments such as `--generic-configurations` (see [azure-cli-tooling-guide](../../azure-cli-tooling-guide/SKILL.md)).

## Provision a hardened Linux app

```bash
RG=rg-orders-prod; LOC=westeurope; PLAN=asp-orders-prod; APP=orders-api

az group create -n $RG -l $LOC
az appservice plan create -g $RG -n $PLAN --is-linux --sku P0v3 --number-of-workers 2
az webapp create -g $RG -p $PLAN -n $APP --runtime "PYTHON:3.13" --assign-identity '[system]'

az webapp update -g $RG -n $APP --https-only true
az webapp config set -g $RG -n $APP --min-tls-version 1.2 --ftps-state Disabled --always-on true \
  --remote-debugging-enabled false --http20-enabled true
az webapp config set -g $RG -n $APP \
  --startup-file "gunicorn -w 2 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000 --timeout 120 app.main:app"
az webapp config appsettings set -g $RG -n $APP --settings \
  SCM_DO_BUILD_DURING_DEPLOYMENT=true \
  DB_PASSWORD="@Microsoft.KeyVault(SecretUri=https://kv-orders.vault.azure.net/secrets/db-password)"
az webapp config set -g $RG -n $APP --generic-configurations '{"healthCheckPath": "/health/ready"}'

# Turn off basic-auth publishing (FTP and SCM); deploy with Entra identities instead
for p in ftp scm; do
  az resource update -g $RG --name $p --namespace Microsoft.Web --resource-type basicPublishingCredentialsPolicies \
    --parent sites/$APP --set properties.allow=false
done

# Let the app's identity read Key Vault secrets
PRINCIPAL=$(az webapp identity show -g $RG -n $APP --query principalId -o tsv)
az role assignment create --assignee-object-id $PRINCIPAL --assignee-principal-type ServicePrincipal \
  --role "Key Vault Secrets User" --scope $(az keyvault show -n kv-orders --query id -o tsv)
```

Python 3.14 (`--runtime "PYTHON:3.14"`) detects FastAPI and starts it without a startup command; keep an explicit
command anyway when you need to control workers, timeouts or the module path.

## ZIP deploy

```bash
# Source package: Oryx builds it because SCM_DO_BUILD_DURING_DEPLOYMENT=true
git archive --format zip -o app.zip HEAD
az webapp deploy -g $RG -n $APP --src-path app.zip --type zip

# To a slot
az webapp deploy -g $RG -n $APP --slot staging --src-path app.zip --type zip
```

Keep `requirements.txt` (or `pyproject.toml`) in the package root, or Oryx reports "Could not find setup.py or
requirements.txt; Not running pip install." Don't ship a local Windows `.venv`.

## GitHub Actions (OIDC)

Federated credential on an app registration or user-assigned identity for `repo:<org>/<repo>:environment:production`;
role **Website Contributor** on the app (and on each slot you deploy to).

```yaml
name: deploy-orders-api
on:
  push:
    branches: [main]

permissions:
  id-token: write
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.13"
      - run: pip install -r requirements.txt && python -m pytest -q
      - run: zip -r app.zip . -x '.git/*' '.venv/*' 'tests/*'
      - uses: actions/upload-artifact@v4
        with:
          name: app
          path: app.zip

  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment: production
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: app
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - uses: azure/webapps-deploy@v3
        with:
          app-name: orders-api
          slot-name: staging
          package: app.zip
      - name: Swap staging into production
        run: az webapp deployment slot swap -g rg-orders-prod -n orders-api --slot staging --target-slot production
```

Publish profiles (`publish-profile:` input) need basic auth enabled; prefer OIDC.

## Azure Pipelines

```yaml
trigger:
  branches:
    include: [main]

pool:
  vmImage: ubuntu-latest

stages:
  - stage: Build
    jobs:
      - job: build
        steps:
          - task: UsePythonVersion@0
            inputs:
              versionSpec: "3.13"
          - script: pip install -r requirements.txt && python -m pytest -q
          - task: ArchiveFiles@2
            inputs:
              rootFolderOrFile: $(Build.SourcesDirectory)
              includeRootFolder: false
              archiveFile: $(Build.ArtifactStagingDirectory)/app.zip
          - publish: $(Build.ArtifactStagingDirectory)/app.zip
            artifact: app

  - stage: Deploy
    jobs:
      - deployment: deploy
        environment: production          # approvals and checks live on the environment
        strategy:
          runOnce:
            deploy:
              steps:
                - task: AzureWebApp@1
                  inputs:
                    azureSubscription: sc-orders-prod     # workload identity federation service connection
                    appType: webAppLinux
                    appName: orders-api
                    deployToSlotOrASE: true
                    resourceGroupName: rg-orders-prod
                    slotName: staging
                    package: $(Pipeline.Workspace)/app/app.zip
                    runtimeStack: "PYTHON|3.13"
```

Swap afterwards with `AzureAppServiceManage@0` (`Action: Swap Slots`) or an `AzureCLI@2` step running
`az webapp deployment slot swap`.

## Custom container from ACR with managed identity

```bash
az webapp create -g $RG -p $PLAN -n $APP --container-image-name acrorders.azurecr.io/orders-api:3f2c1ab --assign-identity '[system]'
PRINCIPAL=$(az webapp identity show -g $RG -n $APP --query principalId -o tsv)
az role assignment create --assignee-object-id $PRINCIPAL --assignee-principal-type ServicePrincipal \
  --role AcrPull --scope $(az acr show -n acrorders --query id -o tsv)
az webapp config set -g $RG -n $APP --generic-configurations '{"acrUseManagedIdentityCreds": true}'
# user-assigned identity instead: also set {"acrUserManagedIdentityID": "<client-id>"}
az webapp config appsettings set -g $RG -n $APP --settings WEBSITES_PORT=8000
```

App Service assumes a custom container listens on port 80; `WEBSITES_PORT` says otherwise. Update the image with
`az webapp config container set -g $RG -n $APP --container-image-name acrorders.azurecr.io/orders-api:<new tag>`.

## Slots and swaps

```bash
az webapp deployment slot create -g $RG -n $APP --slot staging --configuration-source $APP

# Settings that must NOT move with a swap (per-environment values)
az webapp config appsettings set -g $RG -n $APP --slot staging \
  --settings DATABASE_HOST=staging-db.internal --slot-settings DATABASE_HOST

# Warm-up path checked on each instance before traffic moves
az webapp config appsettings set -g $RG -n $APP --slot staging \
  --settings WEBSITE_SWAP_WARMUP_PING_PATH=/health/ready WEBSITE_SWAP_WARMUP_PING_STATUSES=200

# Swap with preview: apply production settings to staging, verify, then complete (or reset)
az webapp deployment slot swap -g $RG -n $APP --slot staging --target-slot production --action preview
az webapp deployment slot swap -g $RG -n $APP --slot staging --target-slot production --action swap

# Roll back: swap the same two slots again
az webapp deployment slot swap -g $RG -n $APP --slot staging --target-slot production
```

What swaps: code, most app settings and connection strings, handler mappings. What stays: settings marked slot-specific,
custom domains, TLS bindings, scale settings, managed identity, VNet integration, IP restrictions. Each slot has its own
managed identity, so grant Key Vault access to the staging slot's identity too. Auto swap
(`az webapp deployment slot auto-swap --slot staging`) suits pipelines without a manual check, not Linux apps that need
long warm-ups.
