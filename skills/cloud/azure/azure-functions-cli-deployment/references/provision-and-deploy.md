# Provision and Deploy: Full Sequences

## Ordered az sequence (Flex Consumption, user-assigned identity)

Generated version: `python ../scripts/gen_functions_deploy.py --app <app> --rg <rg> --location <region>`.

| Step | Command | Why |
|------|---------|-----|
| 1 | `az account set --subscription "$SUBSCRIPTION_ID"` | Never rely on the default subscription |
| 2 | `az group create` | Upsert |
| 3 | `az storage account create --sku Standard_LRS --allow-blob-public-access false --min-tls-version TLS1_2` | Host storage + deployment container |
| 4 | `az storage container create --name app-package` | Deployment package container (created by `functionapp create` too) |
| 5 | `az monitor log-analytics workspace create` + `az monitor app-insights component create --workspace <id>` | Workspace-based Application Insights |
| 6 | `az identity create` | One user-assigned identity for host storage, deployment storage, telemetry |
| 7 | `az functionapp create --flexconsumption-location ... --deployment-storage-auth-type UserAssignedIdentity` | The app; guarded by `az functionapp show` for reruns |
| 8 | `az role assignment create` x4 | Storage Blob Data Owner, Storage Queue Data Contributor, Storage Table Data Contributor (storage), Monitoring Metrics Publisher (App Insights) |
| 9 | `az functionapp config appsettings set` | `AzureWebJobsStorage__accountName`, `__credential=managedidentity`, `__clientId`, `APPLICATIONINSIGHTS_AUTHENTICATION_STRING=ClientId=<id>;Authorization=AAD` |
| 10 | `az functionapp config appsettings delete --setting-names AzureWebJobsStorage` | Remove the key-based connection string `create` added |
| 11 | `az functionapp scale config set --maximum-instance-count N` / `always-ready set --settings http=1` | Cost ceiling and warm HTTP instances |
| 12 | `func azure functionapp publish` / `config-zip` / `azd deploy` | Code |
| 13 | `az storage account update --allow-shared-key-access false` | No keys left to leak |

Role assignments can take a few minutes to propagate; if the first deploy returns 403 on the deployment container, wait
and retry rather than falling back to keys.

## Flex scale and configuration commands

```bash
az functionapp list-flexconsumption-locations --runtime python --query "[].name" -o tsv
az functionapp scale config set -g rg -n app --instance-memory 4096
az functionapp scale config set -g rg -n app --trigger-type http --trigger-settings perInstanceConcurrency=16
az functionapp scale config always-ready set -g rg -n app --settings http=2 function:process_order=1
az functionapp scale config always-ready delete -g rg -n app --setting-names http
az functionapp deployment config set -g rg -n app --deployment-storage-auth-type SystemAssignedIdentity
az functionapp config set -g rg -n app --ftps-state Disabled
```

VNet integration: `--vnet <name> --subnet <name>` on create (or `az functionapp vnet-integration add`); the subnet must be
delegated to `Microsoft.App/environments`, at least /27, and the subscription must have `Microsoft.App` registered.

## Zip packaging rules

- `host.json` must be at the root of the zip (zip the *contents* of the project folder).
- Exclude `.venv`, `.git`, `tests`, `local.settings.json`, `__pycache__`; `.funcignore` does this for Core Tools.
- Remote build (`--build-remote true`, default for `func publish` on Python) installs `requirements.txt` on Linux.
- Local build: on a Linux machine or container run
  `pip install --target .python_packages/lib/site-packages -r requirements.txt`, zip, deploy with `--build-remote false`.
- Check before shipping: `func azure functionapp publish <app> --list-included-files` and `--list-ignored-files`.

## Core Tools publish options

| Option | Use |
|--------|-----|
| `--build remote` / `--build local` | Force the build location |
| `--no-build` | Ship as is (prebuilt `.python_packages`) |
| `--publish-local-settings -i` | Push `local.settings.json` values (asks before overwriting); avoid for prod |
| `--slot <name>` | Premium/Dedicated slot |
| `--additional-packages "<apt pkgs>"` | Extra Linux packages for native builds |
| `--show-keys` | Print function URLs with keys after deploy |
| `--force` | Skip pre-publish checks (avoid) |

## PowerShell with the az CLI

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
az account set --subscription $env:SUBSCRIPTION_ID
$IdentityId = az identity show --name id-orders-prod --resource-group rg-orders-prod --query id --output tsv
az functionapp create --name func-orders-prod --resource-group rg-orders-prod --storage-account stordersprod `
  --flexconsumption-location westeurope --runtime python --runtime-version 3.13 `
  --assign-identity $IdentityId --deployment-storage-name stordersprod `
  --deployment-storage-container-name app-package --deployment-storage-auth-type UserAssignedIdentity `
  --deployment-storage-auth-value $IdentityId --output none
```

Full script: `python ../scripts/gen_functions_deploy.py ... --shell pwsh`.

## Az PowerShell module

```powershell
Connect-AzAccount -Tenant $TenantId
Set-AzContext -Subscription $SubscriptionId
New-AzResourceGroup -Name rg-orders-prod -Location westeurope -Force
New-AzStorageAccount -ResourceGroupName rg-orders-prod -Name stordersprod -Location westeurope `
  -SkuName Standard_LRS -AllowBlobPublicAccess $false
New-AzFunctionApp -ResourceGroupName rg-orders-prod -Name func-orders-prod -StorageAccountName stordersprod `
  -FlexConsumptionLocation westeurope -Runtime Python -RuntimeVersion 3.13 -InstanceMemory 2048 `
  -IdentityType SystemAssigned
Publish-AzWebApp -ResourceGroupName rg-orders-prod -Name func-orders-prod -ArchivePath .\app.zip -Force
```

Use the Az module when the team already scripts in PowerShell objects; the az CLI has the newest Flex flags first.

## azd project layout

```
.
├── azure.yaml            # services: api: { project: ./src, language: python, host: function }
├── infra/
│   ├── main.bicep        # Flex plan, app, storage, identity, roles, App Insights
│   └── main.parameters.json
└── src/                  # function_app.py, host.json, requirements.txt
```

`azd up` = `azd provision` + `azd deploy`. `azd env set` keeps per-environment values in `.azure/<env>/.env` (git-ignored).
`azd pipeline config` creates the federated credential and CI workflow. Bicep authoring:
[azure-bicep-iac-writer](../../azure-bicep-iac-writer/SKILL.md).
