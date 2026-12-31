#!/usr/bin/env bash
# Clean provisioning script.
set -euo pipefail

SUBSCRIPTION_ID="${SUBSCRIPTION_ID:?set SUBSCRIPTION_ID}"
RG="rg-orders-dev"
LOCATION="westeurope"

az account set --subscription "$SUBSCRIPTION_ID"
az group create --name "$RG" --location "$LOCATION" --output none
az storage account create \
  --name "stordersdev001" --resource-group "$RG" \
  --sku Standard_LRS --allow-blob-public-access false --output none
STORAGE_ID=$(az storage account show --name "stordersdev001" --resource-group "$RG" --query id --output tsv)
echo "$STORAGE_ID"
