#!/usr/bin/env bash
# Script with every classic mistake.
RG=rg-orders-dev
az login -u admin@contoso.com -p Sup3rSecret!
az group create --name $RG --location westeurope
az storage account create --name stordersdev001 --resource-group "$RG" --sku Standard_LRS
CONN="DefaultEndpointsProtocol=https;AccountName=stordersdev001;AccountKey=abcdEFGHijklMNOPqrst0123456789==;EndpointSuffix=core.windows.net"
az functionapp create --name func-orders-dev --resource-group "$RG" \
  --storage-account stordersdev001 --consumption-plan-location westeurope \
  --runtime python --runtime-version 3.12 --functions-version 4 --os-type Linux
ID=$(az functionapp show --name func-orders-dev --resource-group "$RG" --query id)
az functionapp list | jq '.[].name'
az ad sp create-for-rbac --name sp-orders-deploy --role Contributor
az sql server create --name sql-orders --resource-group "$RG" --admin-user sqladmin --admin-password 'P@ssw0rd123'
