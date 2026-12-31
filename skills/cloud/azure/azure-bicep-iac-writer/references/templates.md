# Bicep templates for common stacks

Property names verified against the Azure Functions Flex Consumption samples and Container Apps docs (Dec 2026).
API versions shown were current stable versions when written; let the `use-recent-api-versions` linter rule and
`az bicep lint` tell you when newer ones exist.

## 1. Flex Consumption function app with identity-only storage access

```bicep
targetScope = 'resourceGroup'

@description('Short prefix for resource names (3-10 lowercase letters).')
@minLength(3)
@maxLength(10)
param prefix string

@description('Azure region for all resources.')
param location string = resourceGroup().location

@description('Python version for the function app.')
@allowed(['3.11', '3.12', '3.13'])
param pythonVersion string = '3.13'

@description('Instance memory in MB.')
@allowed([512, 2048, 4096])
param instanceMemoryMB int = 2048

var token = uniqueString(resourceGroup().id)
var deploymentContainerName = 'app-package-${toLower(prefix)}'

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: 'log-${prefix}-${token}'
  location: location
  properties: { retentionInDays: 30, sku: { name: 'PerGB2018' } }
}

resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'appi-${prefix}-${token}'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logs.id
    DisableLocalAuth: true            // ingestion only with Entra ID
  }
}

resource storage 'Microsoft.Storage/storageAccounts@2025-06-01' = {
  name: 'st${prefix}${token}'
  location: location
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false       // identity only
  }
  resource blob 'blobServices' = {
    name: 'default'
    resource deployments 'containers' = { name: deploymentContainerName }
  }
}

resource plan 'Microsoft.Web/serverfarms@2024-04-01' = {
  name: 'plan-${prefix}-${token}'
  location: location
  sku: { name: 'FC1', tier: 'FlexConsumption' }
  kind: 'functionapp'
  properties: { reserved: true }
}

resource functionApp 'Microsoft.Web/sites@2024-04-01' = {
  name: 'func-${prefix}-${token}'
  location: location
  kind: 'functionapp,linux'
  tags: { 'azd-service-name': 'api' }
  identity: { type: 'SystemAssigned' }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    functionAppConfig: {
      deployment: {
        storage: {
          type: 'blobContainer'
          value: '${storage.properties.primaryEndpoints.blob}${deploymentContainerName}'
          authentication: { type: 'SystemAssignedIdentity' }
        }
      }
      scaleAndConcurrency: { maximumInstanceCount: 100, instanceMemoryMB: instanceMemoryMB }
      runtime: { name: 'python', version: pythonVersion }
    }
    siteConfig: {
      minTlsVersion: '1.2'
      ftpsState: 'Disabled'
      appSettings: [
        { name: 'AzureWebJobsStorage__accountName', value: storage.name }
        { name: 'AzureWebJobsStorage__credential', value: 'managedidentity' }
        { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: appInsights.properties.ConnectionString }
        { name: 'APPLICATIONINSIGHTS_AUTHENTICATION_STRING', value: 'Authorization=AAD' }
      ]
    }
  }
}

// Built-in role definition IDs (the same in every tenant)
var roles = {
  storageBlobDataOwner: 'b7e6dc6d-f1e8-4753-8033-0f276bb0955b'
  monitoringMetricsPublisher: '3913510d-42f4-4e42-8a64-420c390055eb'
}

resource blobOwner 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storage.id, functionApp.id, roles.storageBlobDataOwner)
  scope: storage
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.storageBlobDataOwner)
    principalId: functionApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource metricsPublisher 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(appInsights.id, functionApp.id, roles.monitoringMetricsPublisher)
  scope: appInsights
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.monitoringMetricsPublisher)
    principalId: functionApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

output functionAppName string = functionApp.name
output functionAppPrincipalId string = functionApp.identity.principalId
```

Built-in role definition IDs are global constants. Check any you add with
`az role definition list --name "<Role Name>" --query "[0].name" -o tsv` (or `python ../../azure-identity-rbac-designer/scripts/role_finder.py`)
and keep them in one shared variable block; never guess them. Queue- or table-triggered functions also need **Storage Queue Data Contributor** /
**Storage Table Data Contributor**. Durable Functions on Azure Storage needs Blob, Queue and Table data roles.

## 2. Same stack with Azure Verified Modules (excerpt)

```bicep
module site 'br/public:avm/res/web/site:0.16.0' = {
  name: 'functionapp'
  params: {
    kind: 'functionapp,linux'
    name: 'func-${prefix}-${token}'
    location: location
    serverFarmResourceId: plan.outputs.resourceId
    managedIdentities: { systemAssigned: true }
    functionAppConfig: {
      deployment: {
        storage: {
          type: 'blobContainer'
          value: '${storage.outputs.primaryBlobEndpoint}${deploymentContainerName}'
          authentication: { type: 'SystemAssignedIdentity' }
        }
      }
      scaleAndConcurrency: { maximumInstanceCount: 100, instanceMemoryMB: 2048 }
      runtime: { name: 'python', version: '3.13' }
    }
  }
}
```

Find current AVM versions in the AVM index (aka.ms/avm) or with the Bicep VS Code extension's completion on
`br/public:avm/`. The `use-recent-module-versions` linter rule flags stale ones.

## 3. Container App with ACR pull identity and a Key Vault secret

```bicep
@description('Container image, e.g. acrorders.azurecr.io/orders-api:3f2c1ab')
param image string

resource uami 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-${prefix}-api'
  location: location
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

resource acrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, uami.id, '7f951dda-4ed3-4680-a7ca-43fe172d538d')
  scope: acr
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d') // AcrPull
    principalId: uami.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource app 'Microsoft.App/containerApps@2025-01-01' = {
  name: 'ca-${prefix}-api'
  location: location
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${uami.id}': {} } }
  properties: {
    environmentId: env.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: { external: true, targetPort: 8000, transport: 'auto', allowInsecure: false }
      registries: [{ server: '${acr.name}.azurecr.io', identity: uami.id }]
      secrets: [{ name: 'db-password', keyVaultUrl: '${kv.properties.vaultUri}secrets/db-password', identity: uami.id }]
    }
    template: {
      containers: [{
        name: 'api'
        image: image
        resources: { cpu: json('0.5'), memory: '1Gi' }
        env: [{ name: 'DB_PASSWORD', secretRef: 'db-password' }]
        probes: [
          { type: 'Readiness', httpGet: { path: '/health/ready', port: 8000 }, periodSeconds: 10 }
          { type: 'Liveness', httpGet: { path: '/health/live', port: 8000 }, periodSeconds: 10 }
        ]
      }]
      scale: { minReplicas: 1, maxReplicas: 10 }
    }
  }
  dependsOn: [acrPull]   // the pull role must exist before the first revision starts
}
```

`dependsOn` is needed here because nothing in the app references the role assignment symbolically.

## 4. User-defined types and loops

```bicep
@description('Queues the app needs, with their max delivery count.')
type queueSpec = {
  @description('Queue name')
  name: string
  @minValue(1)
  maxDeliveryCount: int
}

param queues queueSpec[] = [
  { name: 'orders', maxDeliveryCount: 10 }
  { name: 'emails', maxDeliveryCount: 5 }
]

resource sbQueues 'Microsoft.ServiceBus/namespaces/queues@2024-01-01' = [for q in queues: {
  parent: serviceBus
  name: q.name
  properties: { maxDeliveryCount: q.maxDeliveryCount, deadLetteringOnMessageExpiration: true }
}]

param enablePrivateEndpoint bool = false
resource pe 'Microsoft.Network/privateEndpoints@2024-05-01' = if (enablePrivateEndpoint) {
  // ...
}
```

## 5. Terraform equivalents

| Bicep resource | Terraform (azurerm 4.x) |
|----------------|-------------------------|
| `Microsoft.Web/sites` kind `functionapp,linux` on FC1 | `azurerm_function_app_flex_consumption` |
| `Microsoft.Web/sites` (Linux web app) | `azurerm_linux_web_app` + `azurerm_service_plan` |
| `Microsoft.App/containerApps` | `azurerm_container_app` + `azurerm_container_app_environment` |
| `Microsoft.Authorization/roleAssignments` | `azurerm_role_assignment` (name generated; set `principal_type`) |
| `Microsoft.KeyVault/vaults` | `azurerm_key_vault` with `rbac_authorization_enabled = true` |

Choose Terraform when the organisation already runs it across clouds or needs its plan/state workflow; choose Bicep for
Azure-only teams that want day-zero API coverage and no state file. Don't mix both on the same resources.
