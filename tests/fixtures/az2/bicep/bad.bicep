param location string = resourceGroup().location
param adminPassword string
param storageConnectionString string
param keyVaultName string

resource storage 'Microsoft.Storage/storageAccounts@2021-09-01' = {
  name: 'stordersprod'
  location: 'westeurope'
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    minimumTlsVersion: 'TLS1_0'
    supportsHttpsTrafficOnly: false
    allowBlobPublicAccess: true
    publicNetworkAccess: 'Enabled'
  }
}

resource web 'Microsoft.Web/sites@2022-03-01' = {
  name: 'app-orders'
  location: location
  properties: {
    httpsOnly: false
    siteConfig: {
      appSettings: [
        { name: 'AzureWebJobsStorage', value: 'DefaultEndpointsProtocol=https;AccountName=${storage.name};AccountKey=${storage.listKeys().keys[0].value}' }
      ]
    }
  }
}

resource ra 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: 'orders-blob-reader'
  scope: storage
  properties: {
    roleDefinitionId: '/subscriptions/11111111-2222-3333-4444-555555555555/providers/Microsoft.Authorization/roleDefinitions/2a2b9908-6ea1-4ae2-8e65-a410df84e7d1'
    principalId: web.identity.principalId
  }
}

output storageKey string = storage.listKeys().keys[0].value
output password string = adminPassword
output conn string = 'DefaultEndpointsProtocol=https;AccountName=${storage.name};AccountKey=${storage.listKeys().keys[0].value}'
