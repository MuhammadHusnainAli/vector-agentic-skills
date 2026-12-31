# Script Templates

Both skeletons pass `scripts/az_script_lint.py` with no findings.

## bash

```bash
#!/usr/bin/env bash
# Provision a resource group, storage account and Key Vault for the orders app.
set -euo pipefail

SUBSCRIPTION_ID="${SUBSCRIPTION_ID:?set SUBSCRIPTION_ID}"
ENV="${ENV:-dev}"
LOCATION="${LOCATION:-westeurope}"
RG="rg-orders-${ENV}"
STORAGE="storders${ENV}001"
KV="kv-orders-${ENV}"

az account set --subscription "$SUBSCRIPTION_ID"

az group create --name "$RG" --location "$LOCATION" --tags env="$ENV" app=orders --output none

az storage account create \
  --name "$STORAGE" --resource-group "$RG" --location "$LOCATION" \
  --sku Standard_LRS --kind StorageV2 \
  --allow-blob-public-access false --min-tls-version TLS1_2 \
  --output none

if ! az keyvault show --name "$KV" --resource-group "$RG" --output none 2>/dev/null; then
  az keyvault create --name "$KV" --resource-group "$RG" --location "$LOCATION" \
    --enable-rbac-authorization true --enable-purge-protection true --output none
fi

STORAGE_ID=$(az storage account show --name "$STORAGE" --resource-group "$RG" --query id --output tsv)
echo "Storage: $STORAGE_ID"
```

Notes:
- `${VAR:?message}` fails fast when a required variable is missing.
- Every argument expansion is quoted.
- Values are captured with `--query ... --output tsv`.
- No secrets: the Key Vault uses RBAC, and apps will use managed identity.

## PowerShell 7

```powershell
#Requires -Version 7.3
# Provision a resource group, storage account and Key Vault for the orders app.
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true   # non-zero exit from az throws

$SubscriptionId = $env:SUBSCRIPTION_ID
if (-not $SubscriptionId) { throw 'Set SUBSCRIPTION_ID' }
$Env      = if ($env:ENV) { $env:ENV } else { 'dev' }
$Location = 'westeurope'
$Rg       = "rg-orders-$Env"
$Storage  = "storders${Env}001"

az account set --subscription $SubscriptionId

az group create --name $Rg --location $Location --tags "env=$Env" "app=orders" --output none

az storage account create `
  --name $Storage --resource-group $Rg --location $Location `
  --sku Standard_LRS --kind StorageV2 `
  --allow-blob-public-access false --min-tls-version TLS1_2 `
  --output none

$StorageId = az storage account show --name $Storage --resource-group $Rg --query id --output tsv
Write-Host "Storage: $StorageId"
```

PowerShell 5.1 has no `$PSNativeCommandUseErrorActionPreference`; check `if ($LASTEXITCODE -ne 0) { throw "az failed" }`
after each call instead.

## Reading a secret at use time (when a secret is unavoidable)

```bash
DB_PASSWORD=$(az keyvault secret show --vault-name "$KV" --name db-admin-password --query value --output tsv)
# pass via environment or a file with 0600 permissions, never as a visible CLI argument in CI logs
```

## CI login without secrets (GitHub Actions)

```yaml
permissions:
  id-token: write
  contents: read
steps:
  - uses: azure/login@v3
    with:
      client-id: ${{ vars.AZURE_CLIENT_ID }}
      tenant-id: ${{ vars.AZURE_TENANT_ID }}
      subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
  - run: ./scripts/provision.sh
    env:
      SUBSCRIPTION_ID: ${{ vars.AZURE_SUBSCRIPTION_ID }}
```
