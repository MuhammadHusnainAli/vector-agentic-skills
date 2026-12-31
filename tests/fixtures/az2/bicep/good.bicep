// Good: parameters described, secrets secure, identity-based storage, deterministic role names
@description('Azure region for all resources.')
param location string = resourceGroup().location

@description('Administrator password for the database.')
@secure()
param sqlAdminPassword string

@description('Allowed Python versions.')
@allowed([
  '3.12'
  '3.13'
])
param pythonVersion string = '3.13'

@description('Name of the Key Vault holding app secrets.')
param keyVaultName string

resource storage 'Microsoft.Storage/storageAccounts@2025-06-01' = {
  name: 'st${uniqueString(resourceGroup().id)}'
  location: location
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
  }
}

resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'appi-${uniqueString(resourceGroup().id)}'
  location: location
  kind: 'web'
  properties: { Application_Type: 'web' }
}

resource frontDoorProfile 'Microsoft.Cdn/profiles@2025-06-01' = {
  name: 'afd-${uniqueString(resourceGroup().id)}'
  location: 'global'
  sku: { name: 'Standard_AzureFrontDoor' }
}

resource blobReader 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storage.id, 'reader', '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1')
  scope: storage
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1')
    principalId: appInsights.id
    principalType: 'ServicePrincipal'
  }
}

output storageAccountName string = storage.name
output blobEndpoint string = storage.properties.primaryEndpoints.blob
