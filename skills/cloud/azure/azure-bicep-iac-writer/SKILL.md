---
name: azure-bicep-iac-writer
description: "Write and review Bicep infrastructure as code for Azure application stacks: project layout, Azure Verified Modules from br/public:avm, parameters with @secure(), @allowed and @description, user-defined types, existing resources, loops and conditions, outputs that never leak secrets, Function Apps on Flex Consumption (functionAppConfig with deployment storage, scaleAndConcurrency and runtime), Container Apps, App Service, Key Vault, Storage and Application Insights with identity-based connections, role assignments with deterministic guid() names, what-if previews, deployment stacks with deny settings, bicepconfig.json linter rules, azd's infra/ folder, CI deployment and Terraform equivalents. Lints Bicep for secret parameters without @secure(), listKeys in outputs, hardcoded locations and subscription IDs, TLS 1.0/1.1, public blob access, account-key connection strings, stale API versions and role assignment names without guid(). Use when writing, reviewing or deploying Bicep."
metadata:
  category: cloud
  subcategory: azure
  version: "1.0.0"
---

# Azure Bicep IaC Writer

Bicep compiles to ARM JSON and deploys through Azure Resource Manager, so there's no state file to lose and the newest
resource properties are available the day the API ships. Templates go wrong in familiar ways: a password parameter
without `@secure()` ends up in the deployment history, an output returns `listKeys()` to anyone with read access, a role
assignment with a random name fails on the second deploy, a storage account keeps shared keys on because a connection
string is built in the template, and nobody runs what-if before a change that recreates a database. This skill writes
Bicep that avoids those and deploys it with a preview step.

## Trigger Conditions

Activate this skill when the user:
- Writes or reviews `.bicep` / `.bicepparam` files or `bicepconfig.json`
- Provisions Function Apps (Flex Consumption), Container Apps, App Service, Key Vault, Storage, App Insights in code
- Asks about Azure Verified Modules, modules, user-defined types, what-if, deployment stacks or azd `infra/`
- Converts portal-built resources or ARM JSON to Bicep (`az group export` or the portal's export, then `az bicep decompile`)
- Compares Bicep with Terraform for an Azure project

Service-level settings come from the platform skills: [azure-functions-app-developer](../azure-functions-app-developer/SKILL.md),
[azure-container-apps-deployer](../azure-container-apps-deployer/SKILL.md),
[azure-app-service-deployer](../azure-app-service-deployer/SKILL.md). Roles to assign:
[azure-identity-rbac-designer](../azure-identity-rbac-designer/SKILL.md).

## Project Layout

```
infra/
  main.bicep               # targetScope, parameters, wiring of modules, outputs (non-secret)
  main.bicepparam          # using './main.bicep'; per-environment values (one file per env)
  modules/
    function-app.bicep     # one module per deployable unit
    container-app.bicep
    monitoring.bicep
    rbac.bicep
bicepconfig.json           # linter rules, module aliases
azure.yaml                 # when using azd (services -> infra outputs)
```

- Prefer **Azure Verified Modules** (`br/public:avm/res/<provider>/<type>:<version>`) for standard resources: they bake
  in diagnostics, locks, role assignments and private endpoints. Pin versions; update deliberately.
- Write your own module when AVM doesn't cover the resource or when you need a thin, opinionated wrapper.
- `.bicepparam` files replace JSON parameter files: `using './main.bicep'` gives type checking, and
  `param sqlPassword = readEnvironmentVariable('SQL_PASSWORD')` keeps secrets out of the repo (or use `getSecret()` with Key Vault in `.bicepparam`).

## Rules

| Area | Rule |
|------|------|
| Parameters | `@description` on every param; `@secure()` on passwords, keys, tokens; `@allowed` for small enums; defaults only when safe |
| Location | `param location string = resourceGroup().location`; never hardcode `'westeurope'` in resources |
| Names | Derive from a prefix + `uniqueString(resourceGroup().id)`; respect per-resource length and character rules |
| Secrets | Don't output secrets; don't build connection strings with `listKeys()`; prefer managed identity (`AzureWebJobsStorage__accountName`, `__credential: managedidentity`) |
| Identity | User-assigned identity created first, granted roles, then attached; or system-assigned + roles after |
| Role assignments | `name: guid(scope.id, principalId, roleDefinitionId)`; `principalType: 'ServicePrincipal'` for managed identities (avoids replication-delay failures) |
| Dependencies | Use symbolic references (`storage.id`, `storage.properties...`); `dependsOn` only when no reference exists |
| API versions | Recent stable versions; preview only when a property needs it; the `use-recent-api-versions` linter rule flags stale ones |
| Security defaults | `minimumTlsVersion: 'TLS1_2'`, `supportsHttpsTrafficOnly: true`, `allowBlobPublicAccess: false`, `allowSharedKeyAccess: false` when identities are in place, `httpsOnly: true`, `ftpsState: 'Disabled'` |
| Outputs | IDs, names, endpoints, principal IDs; never keys or connection strings with keys |

## Workflow

```
1. SCOPE     -> targetScope (resourceGroup by default; subscription for RG creation, policy, role at sub scope)
2. MODULES   -> pick AVM modules or write modules/; one per deployable unit
3. PARAMS    -> types, @secure, @allowed, @description; .bicepparam per environment
4. IDENTITY  -> identities and role assignments (guid names, principalType)
5. LINT      -> az bicep lint --file main.bicep; scripts/bicep_lint.py main.bicep modules/
6. PREVIEW   -> az deployment group what-if -g rg -f main.bicep -p main.prod.bicepparam
7. DEPLOY    -> az deployment group create ... or az stack group create ... (deny settings, cleanup)
8. CI        -> lint + what-if on PR, deploy on merge with OIDC (references/deploy-and-ci.md)
```

## Flex Consumption Function App (core)

```bicep
resource plan 'Microsoft.Web/serverfarms@2024-04-01' = {
  name: planName
  location: location
  sku: { name: 'FC1', tier: 'FlexConsumption' }
  kind: 'functionapp'
  properties: { reserved: true }
}

resource functionApp 'Microsoft.Web/sites@2024-04-01' = {
  name: functionAppName
  location: location
  kind: 'functionapp,linux'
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
      scaleAndConcurrency: { maximumInstanceCount: 100, instanceMemoryMB: 2048 }
      runtime: { name: 'python', version: '3.13' }
    }
    siteConfig: {
      minTlsVersion: '1.2'
      appSettings: [
        { name: 'AzureWebJobsStorage__accountName', value: storage.name }
        { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: appInsights.properties.ConnectionString }
        { name: 'APPLICATIONINSIGHTS_AUTHENTICATION_STRING', value: 'Authorization=AAD' }
      ]
    }
  }
}
```

Flex apps don't use `FUNCTIONS_WORKER_RUNTIME`, `WEBSITE_CONTENTSHARE` or `WEBSITE_CONTENTAZUREFILECONNECTIONSTRING`;
runtime and scale live in `functionAppConfig`. The identity needs **Storage Blob Data Owner** on the account (host
storage and the deployment container) and **Monitoring Metrics Publisher** on App Insights for Entra-auth ingestion.
Full stack with roles: [templates.md](references/templates.md).

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| BIC001 | high | Secret-looking parameter (password, key, token, secret, connection string) without `@secure()` |
| BIC002 | high | Output exposes a secret: `listKeys(`, `listCredentials(`, `primaryKey`, connection string with `AccountKey`, or a `@secure` param |
| BIC003 | medium | Hardcoded location string in a resource instead of a `location` parameter |
| BIC004 | high | `supportsHttpsTrafficOnly: false`, `httpsOnly: false`, or `minimumTlsVersion`/`minTlsVersion` 1.0/1.1 |
| BIC005 | high | `allowBlobPublicAccess: true` |
| BIC006 | low | `publicNetworkAccess: 'Enabled'` (confirm it is intended) |
| BIC007 | low | API version older than two years (`--today`, default 2026-12-31), except versions that are still the latest stable |
| BIC008 | high | Role assignment `name` not built with `guid(...)` |
| BIC009 | medium | Hardcoded subscription ID or tenant GUID |
| BIC010 | medium | Connection string with `AccountKey=` built in the template (use managed identity) |
| BIC011 | low | Parameter without `@description` |

## Output

Bicep files (main, modules, .bicepparam), `bicepconfig.json`, the what-if and deploy commands or CI workflow, and lint
findings with fixes.

## Scripts

```bash
python scripts/bicep_lint.py infra/main.bicep                 # one file
python scripts/bicep_lint.py infra/                           # every .bicep under a directory
python scripts/bicep_lint.py infra/ --today 2026-12-31 --json # API-version age reference date, JSON output
```

`scripts/bicep_lint.py` is a line-based checker (standard library only) for the review codes above. It complements
`az bicep lint`, which knows resource schemas; run both. Exit 0 clean, 1 high/medium findings, 2 unreadable input.

## Additional Resources

| File | Content |
|------|---------|
| [templates.md](references/templates.md) | Flex Consumption function app with storage, App Insights and roles; Container App with ACR pull identity and Key Vault secret; AVM version; user-defined types; Terraform equivalents |
| [deploy-and-ci.md](references/deploy-and-ci.md) | bicepconfig.json, lint/build/decompile, what-if, deployment stacks with deny settings, azd, GitHub Actions and Azure Pipelines deployment with OIDC |
