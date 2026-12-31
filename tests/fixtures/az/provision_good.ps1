# Clean PowerShell provisioning script.
$ErrorActionPreference = 'Stop'
$SubscriptionId = $env:SUBSCRIPTION_ID
$Rg = 'rg-orders-dev'
az account set --subscription $SubscriptionId
az group create --name $Rg --location westeurope --output none
$Id = az group show --name $Rg --query id --output tsv
Write-Host $Id
