---
name: azure-functions-cli-deployment
description: "Provision and deploy Python Azure Function Apps from the command line: Flex Consumption with az functionapp create --flexconsumption-location, instance memory, always-ready instances, identity-based deployment storage and AzureWebJobsStorage, RBAC role assignments, Application Insights with Entra auth, then code deployment with func azure functionapp publish (remote build), az functionapp deployment source config-zip, or azd up/deploy; PowerShell equivalents, Premium/Dedicated deployment slots with swap, Functions on Azure Container Apps (func azurecontainerapps deploy), verification, rollback, and troubleshooting of failed deployments. Generates an idempotent bash or PowerShell provision-and-deploy script and validates resource names. Use when deploying a Function App manually or from scripts, creating its Azure resources with the CLI, or fixing a deployment that failed or shows no functions."
metadata:
  category: cloud
  subcategory: azure
  version: "1.0.0"
---

# Azure Functions CLI Deployment

Most failed Function App deployments come down to a few causes: the app was created on the legacy Consumption plan, the
package was built on Windows, `host.json` wasn't at the zip root, or the identity had no role on the storage account,
so the host can't start and the portal shows "no functions found". This skill provisions a Flex Consumption app the
current way (managed identity everywhere, no storage keys) and deploys Python code with Core Tools, zip deploy or azd,
then checks that the functions actually loaded.

## Trigger Conditions

Activate this skill when the user:
- Creates a Function App and its resources with `az`, PowerShell or azd
- Deploys code with `func azure functionapp publish`, `config-zip` or `azd deploy`
- Uses deployment slots on Premium/Dedicated, or runs Functions on Container Apps
- Has a deployment that succeeded but shows no functions, 503s or "host is not running"
- Needs a repeatable provision-and-deploy script for dev/test environments

Repeatable environments belong in IaC ([azure-bicep-iac-writer](../azure-bicep-iac-writer/SKILL.md)); automated releases
in CI/CD ([azure-functions-cicd-pipeline](../azure-functions-cicd-pipeline/SKILL.md)). Writing the app:
[azure-functions-app-developer](../azure-functions-app-developer/SKILL.md). CLI basics:
[azure-cli-tooling-guide](../azure-cli-tooling-guide/SKILL.md).

## Deployment Methods

| Method | Command | Builds Python deps | Best for |
|--------|---------|--------------------|----------|
| Core Tools publish | `func azure functionapp publish <app>` | Remote build (default) | Developer deploys, quick iterations |
| Zip deploy | `az functionapp deployment source config-zip --src app.zip --build-remote true` | Remote build or prebuilt `.python_packages` | Scripts, packages built in CI |
| azd | `azd up` / `azd deploy` | Remote build | Template-based projects with Bicep in `infra/` |
| CI/CD | `Azure/functions-action@v1`, `AzureFunctionApp@2` | Either | Production releases |
| Container | `func azurecontainerapps deploy` or `az containerapp create` | In the image | Custom images, Container Apps environments |

Build Python packages on Linux (remote build, a Linux CI runner, or a container). Never ship a `.python_packages` built on
Windows or macOS: native wheels won't load.

## A. Provision a Flex Consumption app (bash)

```bash
set -euo pipefail
az account set --subscription "$SUBSCRIPTION_ID"
az group create --name rg-orders-prod --location westeurope --output none
az storage account create --name stordersprod --resource-group rg-orders-prod --location westeurope \
  --sku Standard_LRS --allow-blob-public-access false --min-tls-version TLS1_2 --output none
az identity create --name id-orders-prod --resource-group rg-orders-prod --output none
IDENTITY_ID=$(az identity show --name id-orders-prod --resource-group rg-orders-prod --query id --output tsv)

az functionapp create --name func-orders-prod --resource-group rg-orders-prod --storage-account stordersprod \
  --flexconsumption-location westeurope --runtime python --runtime-version 3.13 --instance-memory 2048 \
  --assign-identity "$IDENTITY_ID" \
  --deployment-storage-name stordersprod --deployment-storage-container-name app-package \
  --deployment-storage-auth-type UserAssignedIdentity --deployment-storage-auth-value "$IDENTITY_ID" --output none
```

Then grant roles, switch `AzureWebJobsStorage` to identity and set scale. The full ordered sequence (with Application
Insights, role assignments, always-ready instances and disabling shared keys) is in
[references/provision-and-deploy.md](references/provision-and-deploy.md), or generate it:
`python scripts/gen_functions_deploy.py --app func-orders-prod --rg rg-orders-prod --location westeurope`.

Flex essentials: Linux only; one app per plan; 512/2048/4096 MB instances; up to 1000 instances; always-ready instances
(`http=1`) remove cold starts for HTTP; no deployment slots; regional quota 250 cores per subscription; check regions
with `az functionapp list-flexconsumption-locations`.

## B. Deploy code

```bash
# From the project root (function_app.py, host.json, requirements.txt at the top level)
func azure functionapp publish func-orders-prod                 # remote build on Linux
func azure functionapp publish func-orders-prod --list-included-files   # check what goes into the package

# Zip deploy: zip the folder *contents*, not the folder
zip -r app.zip . -x '.git/*' '.venv/*' 'tests/*' 'local.settings.json'
az functionapp deployment source config-zip --name func-orders-prod --resource-group rg-orders-prod \
  --src app.zip --build-remote true
```

Remote build times out if the package build stalls; install private packages via `PIP_EXTRA_INDEX_URL`. To deploy a
package already built on Linux CI (`pip install --target .python_packages/lib/site-packages`), zip it and deploy with
`--build-remote false`.

## C. azd

```bash
azd init --template functions-quickstart-python-http-azd    # or azd init in an existing repo with azure.yaml
azd env new orders-prod
azd env set AZURE_LOCATION westeurope
azd up                       # provision (infra/*.bicep) + deploy
azd deploy                   # code only
azd pipeline config          # create GitHub Actions / Azure Pipelines with OIDC
azd down --purge             # tear down, purging soft-deleted Key Vaults etc.
```

## D. PowerShell

The same steps in PowerShell 7 with the `az` CLI (`$ErrorActionPreference = 'Stop'`,
`$PSNativeCommandUseErrorActionPreference = $true`, backtick line continuations):
`python scripts/gen_functions_deploy.py ... --shell pwsh`. Az PowerShell module equivalents
(`New-AzFunctionApp -FlexConsumptionLocation`) are in [references/provision-and-deploy.md](references/provision-and-deploy.md).

## E. Premium / Dedicated with deployment slots

```bash
az functionapp plan create --name plan-orders-prod --resource-group rg-orders-prod --location westeurope \
  --sku EP1 --is-linux --min-instances 1 --max-burst 10
az functionapp create --name func-orders-prod --resource-group rg-orders-prod --plan plan-orders-prod \
  --storage-account stordersprod --runtime python --runtime-version 3.13 --functions-version 4 --assign-identity "[system]"
az functionapp deployment slot create --name func-orders-prod --resource-group rg-orders-prod --slot staging
func azure functionapp publish func-orders-prod --slot staging
az functionapp deployment slot swap --name func-orders-prod --resource-group rg-orders-prod --slot staging --target-slot production
```

Choose Premium when you need slots, always-warm instances with VNet on Windows, or are already standardised on it. Slot
details, sticky settings and swap-with-preview: [references/slots-containers-rollback.md](references/slots-containers-rollback.md).

## F. Functions on Azure Container Apps

```bash
func init --docker-only                     # adds a Dockerfile to an existing project
az acr build --registry crordersprod --image orders-func:1.0.0 .
az functionapp create --name func-orders-aca --resource-group rg-orders-prod --storage-account stordersprod \
  --environment cae-orders-prod --workload-profile-name Consumption \
  --image crordersprod.azurecr.io/orders-func:1.0.0 --registry-server crordersprod.azurecr.io \
  --assign-identity "$IDENTITY_ID" --functions-version 4 --runtime python
```

Use this when the app needs a custom image (system packages, ML libraries) or shares a Container Apps environment with
other services. Container platform details: [azure-container-apps-deployer](../azure-container-apps-deployer/SKILL.md).

## Verify and Roll Back

```bash
az functionapp function list --name func-orders-prod --resource-group rg-orders-prod --query "[].name" -o tsv
func azure functionapp list-functions func-orders-prod --show-keys
func azure functionapp logstream func-orders-prod
curl -fsS "https://func-orders-prod.azurewebsites.net/api/health"
```

Roll back by redeploying the previous package (keep versioned zips or CI artifacts), swapping slots back (Premium), or
moving Container Apps traffic to the previous revision. Flex Consumption has no slots, so keep the last good package.

| Symptom | Cause | Fix |
|---------|-------|-----|
| Deploy OK, zero functions | Import error, unregistered blueprint, `host.json` not at zip root | `func azure functionapp logstream`; App Insights traces; `python -c "import function_app"` |
| 503 / "Function host is not running" | Identity lacks storage roles, wrong `AzureWebJobsStorage__*` settings, startup >30 s | Assign Storage Blob Data Owner (+ queue/table); fix settings; lazy-import heavy modules |
| `ModuleNotFoundError` in Azure | Package built on Windows, or remote build skipped | Use remote build or build on Linux |
| Remote build fails | Private feed, native deps, timeout | `PIP_EXTRA_INDEX_URL`; prebuilt wheels; build in CI |
| `InsufficientQuota` on create | Flex 250-core regional quota (always-ready counts) | Lower memory/always-ready or request quota |
| 403 on deployment storage | Deployment identity lacks Storage Blob Data Contributor/Owner | Assign role on the storage account |

## Workflow

```
1. DECIDE   -> plan (Flex default; Premium for slots), identity (user-assigned), region with Flex support
2. VALIDATE -> scripts/gen_functions_deploy.py --check (names, region, Python version)
3. PROVISION-> RG, storage, monitoring, identity, app, roles, identity-based settings, scale
4. DEPLOY   -> func publish / config-zip / azd deploy (remote build)
5. VERIFY   -> function list, health endpoint, logstream, App Insights failures
6. HARDEN   -> disable shared-key access, private endpoints/VNet if required, alerts
7. AUTOMATE -> move to Bicep + CI/CD once the shape is settled
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| AFC001 | high | New app on legacy Consumption (`--consumption-plan-location`, Y1) instead of Flex |
| AFC002 | high | `AzureWebJobsStorage` / deployment storage uses account keys instead of managed identity |
| AFC003 | high | Python dependencies built on Windows/macOS and shipped with remote build disabled |
| AFC004 | medium | No role assignments for the app identity on storage / App Insights |
| AFC005 | medium | Production HTTP app on Flex with no always-ready instances while latency matters |
| AFC006 | medium | Deployment not verified (function list, health check) after publish |
| AFC007 | medium | No rollback path (no kept package, no slot, no previous revision) |
| AFC008 | low | Storage shared-key access left enabled after switching to identity |
| AFC009 | low | Invalid or colliding names (storage 3-24 lowercase, app >32 chars sharing storage) |

## Output

A provision-and-deploy script (bash or PowerShell) or command sequence, the deploy command, verification commands, and a
rollback note.

## Scripts

`scripts/gen_functions_deploy.py` writes an idempotent provision-and-deploy script for a Flex Consumption Python app and
validates names first.

```bash
python scripts/gen_functions_deploy.py --app func-orders-prod --rg rg-orders-prod --location westeurope > deploy.sh
python scripts/gen_functions_deploy.py --app func-orders-prod --rg rg-orders-prod --location westeurope \
  --shell pwsh --identity system --deploy zip --always-ready-http 1 > deploy.ps1
python scripts/gen_functions_deploy.py --app func-orders-prod --rg rg-orders-prod --location westeurope --check
python scripts/gen_functions_deploy.py ... --verify    # runs azure-cli-tooling-guide's az_script_lint.py on the output
```

Options: `--storage`, `--python` (3.11-3.14), `--memory 512|2048|4096`, `--identity user|system`, `--identity-name`,
`--always-ready-http N`, `--max-instances N`, `--deploy func|zip|azd|none`. Exit 0 generated/valid, 1 invalid names, 2 bad
arguments.

## Additional Resources

| File | Content |
|------|---------|
| [provision-and-deploy.md](references/provision-and-deploy.md) | Full ordered az sequence, PowerShell (az and Az module), azd layout, zip packaging rules |
| [slots-containers-rollback.md](references/slots-containers-rollback.md) | Premium/Dedicated slots and swaps, Functions on Container Apps, rollback, troubleshooting |
