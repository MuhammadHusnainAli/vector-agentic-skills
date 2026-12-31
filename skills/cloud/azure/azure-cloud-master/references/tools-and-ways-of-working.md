# Ways to Work with Azure

All tools below call Azure Resource Manager (ARM) at `https://management.azure.com` for the control plane, and service
endpoints (for example `https://<account>.blob.core.windows.net`) for the data plane. Authentication is always Microsoft
Entra ID; the difference is how a token is obtained and how changes are recorded.

## Azure portal

- `https://portal.azure.com`. Good for discovery, metrics, Log Analytics queries, "Diagnose and solve problems"
  (Flex Consumption has dedicated Deployment and Quota diagnostics), cost analysis, and the JSON view of any resource
  (use it to learn the ARM shape before writing Bicep).
- Export: resource group > *Export template* gives ARM JSON; decompile to Bicep with `az bicep decompile --file template.json`.
- Rule: never the only record of a production change.

## Azure CLI (`az`)

- Cross-platform Python-based CLI. Install: `winget install -e --id Microsoft.AzureCLI` (Windows),
  `brew install azure-cli` (macOS), Microsoft's apt/dnf repositories on Linux. Upgrade with `az upgrade`.
- Login: `az login` (browser), `az login --use-device-code`, `az login --service-principal ...`,
  `az login --identity` (managed identity on an Azure host), federated token in CI via `azure/login`.
- Shape of commands: `az <group> <subgroup> <verb> --flags`. `--output table|json|tsv|yaml|none`, `--query '<JMESPath>'`.
- Extensions add command groups (`az extension add --name containerapp --upgrade`).
- Details and script hygiene: [azure-cli-tooling-guide](../../azure-cli-tooling-guide/SKILL.md).

## Azure PowerShell (`Az` module)

- `Install-Module Az -Scope CurrentUser -Repository PSGallery`; `Connect-AzAccount` (add `-Identity` for managed identity,
  `-UseDeviceAuthentication`, or `-ServicePrincipal -Tenant ... -CertificateThumbprint ...`).
- Objects flow through the pipeline: `Get-AzFunctionApp -ResourceGroupName rg | Where-Object State -eq 'Running'`.
- Choose it when the team, runbooks (Azure Automation) or Windows tooling are PowerShell-first. Don't mix az and Az in one script.

## Azure Developer CLI (`azd`)

- Developer workflow over Bicep/Terraform: `azd init -t <template>` (for example `functions-quickstart-python-http-azd`),
  `azd up` (= `azd provision` + `azd deploy`), `azd env new staging`, `azd down --purge`.
- `azure.yaml` maps services (`host: function | containerapp | appservice | staticwebapp | aks`) to code folders; `infra/`
  holds Bicep or Terraform. Environments live in `.azure/<env>/.env`.
- `azd pipeline config` creates a GitHub Actions or Azure Pipelines definition with federated credentials.
- Best for: starting from a working template, per-developer environments, demos, small teams owning app + infra.

## Bicep and ARM templates

- Bicep is the Azure-native declarative language; `az deployment group create -g rg -f main.bicep -p main.bicepparam`.
- `az deployment group what-if` shows the diff before applying; deployment stacks (`az stack group create`) manage
  lifecycle and deny-settings for a set of resources.
- Azure Verified Modules (AVM) in the public Bicep registry (`br/public:avm/res/...`) give reviewed building blocks.
- See [azure-bicep-iac-writer](../../azure-bicep-iac-writer/SKILL.md).

## Terraform

- `azurerm` provider for most resources, `azapi` for resources or properties that `azurerm` doesn't cover yet (calls ARM
  directly with any API version). Remote state in a Storage account with blob versioning and RBAC (`use_azuread_auth = true`).
- Choose when the estate is multi-cloud or the platform team already runs Terraform. Known Flex Consumption quirk: with
  `azurerm`, check the current provider docs for the Flex resource (`azurerm_function_app_flex_consumption`).

## SDKs

- Python: `azure-identity` + service packages (`azure-storage-blob`, `azure-servicebus`, `azure-keyvault-secrets`,
  `azure-cosmos`, `azure-monitor-opentelemetry`).
- `DefaultAzureCredential()` tries environment variables, workload identity, managed identity, Azure CLI, azd and
  PowerShell credentials in order, so the same code runs locally (your `az login`) and in Azure (managed identity).
  In production you can pin to `ManagedIdentityCredential(client_id=...)` for faster, deterministic startup.

```python
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient

credential = DefaultAzureCredential()
blobs = BlobServiceClient("https://stordersprod001.blob.core.windows.net", credential=credential)
```

## REST and `az rest`

- `az rest --method get --url "https://management.azure.com/subscriptions/{subscriptionId}/providers/Microsoft.Web/sites?api-version=2024-04-01"`
  (`{subscriptionId}` is substituted by az). Use for preview features or properties the CLI lacks.

## VS Code

- Extensions: Azure Functions, Azure Resources, Azure Container Apps, Bicep, Azure Developer CLI. Great for local Functions
  debugging (F5 with Azurite), browsing resources and deploying dev apps. Production goes through pipelines.

## Cloud Shell

- Browser shell with az, Az PowerShell, azd, Terraform, kubectl, func preinstalled; persistent `$HOME` via an Azure Files
  share. Sessions time out after inactivity; no private-network reach unless you deploy Cloud Shell into a VNet.

## CI/CD

- GitHub Actions: `azure/login@v3` with OIDC (`permissions: id-token: write`) and a user-assigned managed identity or Entra
  app with a federated credential. Azure Pipelines: service connection using workload identity federation.
- Function App specifics: [azure-functions-cicd-pipeline](../../azure-functions-cicd-pipeline/SKILL.md).

## Choosing quickly

| Situation | Tool |
|-----------|------|
| "I need it once, now, to look at something" | Portal or `az` |
| "Spin up app + infra from a sample" | `azd init -t ... && azd up` |
| "This will run in prod for years" | Bicep or Terraform, deployed by a pipeline |
| "Automate an operational task" | `az` script (bash) or Az PowerShell runbook |
| "My app needs to read a blob" | SDK + `DefaultAzureCredential` |
| "The CLI doesn't support this property yet" | `az rest` or `azapi` |
