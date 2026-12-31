# PowerShell script without strict mode.
$Rg = 'rg-orders-dev'
az group create --name $Rg --location westeurope
az appservice plan create --name plan-orders --resource-group $Rg --sku Y1 --is-linux
$Plan = az appservice plan show --name plan-orders --resource-group $Rg
