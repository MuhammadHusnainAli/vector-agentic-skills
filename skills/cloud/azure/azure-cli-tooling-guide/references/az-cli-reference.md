# Azure CLI Reference

## Login and identity

```bash
az login                                   # browser / WAM broker; lists subscriptions to choose from
az login --tenant 00000000-0000-0000-0000-000000000000
az login --use-device-code                 # no local browser
az login --identity                        # system-assigned managed identity on an Azure host
az login --service-principal -u "$APP_ID" -t "$TENANT_ID" --certificate ./sp.pem
az login --service-principal -u "$AZURE_CLIENT_ID" -t "$AZURE_TENANT_ID" --federated-token "$OIDC_TOKEN"
az account show                            # who am I, which subscription
az account list --query "[].{name:name, id:id, default:isDefault}" -o table
az account set --subscription "<id-or-name>"
az account get-access-token --resource https://management.azure.com --query expiresOn -o tsv
az logout
```

For user-assigned managed identity, recent CLI versions use `az login --identity --client-id <id>` (older versions used
`--username <client-id>`); check `az login --help` on the installed version.

Common errors:

| Error | Cause | Fix |
|-------|-------|-----|
| `AADSTS50076` / `AADSTS50079` | MFA required (often username/password login) | Interactive or device-code login; OIDC/certificate for automation |
| `AADSTS700016` | Wrong tenant for the app | `--tenant` |
| `AADSTS70021` / `AADSTS700213` | Federated credential subject doesn't match | Fix subject (`repo:org/repo:environment:prod`, branch, PR) |
| `SubscriptionNotFound` | Wrong tenant/subscription selected | `az account set` |
| `AuthorizationFailed` | Missing RBAC on the scope | Assign the narrowest role; wait a few minutes for propagation |
| `The refresh token has expired` | Stale cached login | `az login` again |

## Configuration

```bash
az config set core.output=table                   # changes the default output for this user (scripts should pass -o explicitly)
az config set defaults.group=rg-orders-dev defaults.location=westeurope
az config set extension.dynamic_install_allow_preview=false
az config set core.collect_telemetry=false
az config unset defaults.group
```

Environment variables: `AZURE_CONFIG_DIR` (separate profiles, e.g. per CI job), `AZURE_CORE_OUTPUT`, `AZURE_CORE_ONLY_SHOW_ERRORS=true`.

## Extensions

```bash
az extension list-available -o table
az extension add --name containerapp --upgrade
az extension add --name application-insights --upgrade
az extension update --name containerapp
az extension remove --name containerapp
```

Pin extension versions in CI (`--version x.y.z`) when a preview extension changes behaviour.

## JMESPath recipes

```bash
# filter + project
az resource list -g rg-orders-prod --query "[?type=='Microsoft.Web/sites'].{name:name, kind:kind}" -o table
# one value
az storage account show -g rg -n stordersprod --query "primaryEndpoints.blob" -o tsv
# contains / starts_with
az group list --query "[?starts_with(name, 'rg-orders')].name" -o tsv
# length / sort
az functionapp list --query "length([?state=='Running'])"
az vm list --query "sort_by([], &name)[].name" -o tsv
# nested arrays
az functionapp config appsettings list -g rg -n func-orders --query "[?name=='FUNCTIONS_EXTENSION_VERSION'].value | [0]" -o tsv
# tags
az resource list --tag env=prod --query "[].{name:name, owner:tags.owner}" -o table
```

`-o tsv` prints no header and unquoted values, ideal for `$(...)`. Arrays print one item per line.

## az rest

```bash
az rest --method get \
  --url "https://management.azure.com/subscriptions/{subscriptionId}/resourceGroups/rg-orders/providers/Microsoft.Web/sites?api-version=2024-04-01" \
  --query "value[].name" -o tsv

az rest --method patch \
  --url "https://management.azure.com/subscriptions/{subscriptionId}/resourceGroups/rg/providers/Microsoft.Web/sites/func-orders?api-version=2024-04-01" \
  --body @patch.json

# Microsoft Graph (resource inferred from URL)
az rest --method get --url "https://graph.microsoft.com/v1.0/me"
```

## Bicep through az

```bash
az bicep install && az bicep version
az bicep build --file main.bicep               # to ARM JSON
az bicep decompile --file exported.json        # ARM -> Bicep starting point
az deployment group what-if -g rg -f main.bicep -p main.bicepparam
az deployment group create  -g rg -f main.bicep -p main.bicepparam --name "deploy-$(date +%Y%m%d%H%M)"
az deployment sub create -l westeurope -f sub.bicep    # subscription-scope (resource groups, policies)
```

## Useful everyday commands

```bash
az group create -n rg-orders-dev -l westeurope --tags env=dev owner=team-orders
az resource list -g rg-orders-dev -o table
az group delete -n rg-orders-dev --yes --no-wait
az monitor activity-log list -g rg-orders-prod --offset 1h --query "[].{op:operationName.value, who:caller, status:status.value}" -o table
az provider register --namespace Microsoft.App          # needed for Flex VNet integration and Container Apps
az provider show -n Microsoft.App --query registrationState -o tsv
az interactive                                          # autocompletion shell with examples
az find "functionapp create"                            # AI-free example search
```

## Long-running operations

- `--no-wait` returns immediately; follow with `az <resource> wait --created` / `--updated` / `--deleted`.
- `az deployment group create` waits by default; use `--no-wait` + `az deployment group wait --name ... --created`.

## Cloud Shell

`https://shell.azure.com`: Bash or PowerShell with az, azd, func, Terraform, kubectl. Mounts an Azure Files share at
`~/clouddrive`. Already logged in as you; use it when you can't install tools locally.
