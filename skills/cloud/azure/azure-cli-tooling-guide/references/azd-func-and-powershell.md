# azd, Core Tools and Azure PowerShell

## Azure Developer CLI (azd)

azd treats an app and its infrastructure as one project described by `azure.yaml`:

```yaml
name: orders
metadata:
  template: functions-quickstart-python-http-azd
services:
  api:
    project: ./src/api
    language: python
    host: function          # function | containerapp | appservice | staticwebapp | aks
infra:
  provider: bicep           # or terraform
  path: infra
hooks:
  postprovision:
    shell: sh
    run: ./scripts/seed.sh
```

| Command | What it does |
|---------|--------------|
| `azd auth login` | Separate login from az (`--use-device-code`, `--client-id ... --federated-credential-provider github` in CI) |
| `azd init -t <template>` | Clone a template (Awesome azd gallery); `azd init` alone detects an existing app |
| `azd env new <name>` / `azd env select` / `azd env list` | Per-environment settings in `.azure/<env>/.env` |
| `azd env set KEY value` / `azd env get-values` | Parameters fed to Bicep (`main.parameters.json` reads `${AZURE_LOCATION}` etc.) |
| `azd provision` | Deploy `infra/` (Bicep/Terraform); `--preview` shows what-if |
| `azd package` / `azd deploy [service]` | Build and push code to the hosts |
| `azd up` | package + provision + deploy |
| `azd monitor --overview` | Open Application Insights |
| `azd pipeline config` | Create a CI pipeline with federated credentials (GitHub Actions or `--provider azdo`) |
| `azd down --purge --force` | Delete resources, purge soft-deleted Key Vault / App Configuration |
| `azd hooks run <hook>` | Run lifecycle hooks manually |

Use azd when you start from a template or want developers to own full environments. For shared platform resources, keep
plain Bicep/Terraform pipelines.

Useful Functions templates: `functions-quickstart-python-http-azd` (Flex Consumption, HTTP, managed identity,
VNet option), plus quickstarts for Service Bus, Event Hubs, Cosmos DB, Durable Functions and MCP servers in the
Awesome azd gallery (search "functions" at `https://azure.github.io/awesome-azd/`).

## Azure Functions Core Tools (func)

| Command | Purpose |
|---------|---------|
| `func init MyApp --worker-runtime python --model V2` | New Python v2 project (`function_app.py`, `host.json`, `local.settings.json`) |
| `func new --template "Http Trigger" --name hello --authlevel function` | Add a function (appends to `function_app.py` for v2) |
| `func templates list -l python` | List templates |
| `func start` (alias of `func run` in newer Core Tools) | Run locally on :7071; newer versions auto-start Azurite when `AzureWebJobsStorage=UseDevelopmentStorage=true` (`--no-azurite` to skip) |
| `func azure functionapp publish <app>` | Deploy; Python uses remote build by default; `--no-build` for a prebuilt `.python_packages` |
| `func azure functionapp publish <app> --publish-local-settings -i` | Also push local.settings.json values (careful) |
| `func azure functionapp list-functions <app> --show-keys` | Verify deployment, show invoke URLs |
| `func azure functionapp logstream <app>` | Live logs (`--browser` opens Live Metrics) |
| `func azure functionapp fetch-app-settings <app>` | Pull app settings into local.settings.json (encrypted) |
| `func settings add KEY value` / `func settings encrypt` | Manage local.settings.json |
| `func pack` | Build a deployment zip locally |
| `func azurecontainerapps deploy ...` | Deploy a containerised function app to Container Apps |
| `func durable get-instances` etc. | Durable Functions management |

Recent Core Tools releases add `func setup` (install host/workers/bundles per stack), `func quickstart` (scaffold full
sample apps, `--template http-trigger-python-azd`) and workload management (`func workload list`). Run `func --help` on
the installed version; some of these were preview at the end of 2026.

## Azure PowerShell equivalents

| Task | az | Az PowerShell |
|------|----|---------------|
| Login | `az login` | `Connect-AzAccount` |
| Managed identity login | `az login --identity` | `Connect-AzAccount -Identity` |
| Pick subscription | `az account set -s <id>` | `Set-AzContext -Subscription <id>` |
| Resource group | `az group create -n rg -l westeurope` | `New-AzResourceGroup -Name rg -Location westeurope` |
| Storage account | `az storage account create -n st -g rg --sku Standard_LRS` | `New-AzStorageAccount -Name st -ResourceGroupName rg -SkuName Standard_LRS -Location westeurope` |
| Flex function app | `az functionapp create --flexconsumption-location westeurope ...` | `New-AzFunctionApp -FlexConsumptionLocation westeurope -Runtime Python -RuntimeVersion 3.13 ...` |
| App settings | `az functionapp config appsettings set --settings K=V` | `Update-AzFunctionAppSetting -AppSetting @{K='V'}` |
| Zip deploy | `az functionapp deployment source config-zip --src app.zip` | `Publish-AzWebApp -ResourceGroupName rg -Name app -ArchivePath app.zip` |
| Role assignment | `az role assignment create --assignee <oid> --role "<role>" --scope <id>` | `New-AzRoleAssignment -ObjectId <oid> -RoleDefinitionName "<role>" -Scope <id>` |
| Bicep deploy | `az deployment group create -g rg -f main.bicep` | `New-AzResourceGroupDeployment -ResourceGroupName rg -TemplateFile main.bicep` |
| What-if | `az deployment group what-if ...` | `New-AzResourceGroupDeployment ... -WhatIf` |
| Query | `--query "[].name" -o tsv` | `| Select-Object -ExpandProperty Name` |

Check exact `New-AzFunctionApp` Flex parameters with `Get-Help New-AzFunctionApp -Full` on the installed Az.Functions
version (deployment storage parameters: `-DeploymentStorageName`, `-DeploymentStorageContainerName`, `-DeploymentStorageAuthType`).
