# Bicep: tooling, deployment and CI

## bicepconfig.json

```json
{
  "analyzers": {
    "core": {
      "enabled": true,
      "rules": {
        "no-hardcoded-location": { "level": "error" },
        "no-hardcoded-env-urls": { "level": "error" },
        "secure-parameter-default": { "level": "error" },
        "secure-secrets-in-params": { "level": "error" },
        "outputs-should-not-contain-secrets": { "level": "error" },
        "use-secure-value-for-secure-inputs": { "level": "error" },
        "use-recent-api-versions": { "level": "warning" },
        "use-recent-module-versions": { "level": "warning" },
        "use-resource-id-functions": { "level": "warning" },
        "use-description-params": { "level": "warning" },
        "no-unused-params": { "level": "warning" },
        "no-unused-vars": { "level": "warning" },
        "no-unnecessary-dependson": { "level": "warning" },
        "use-stable-resource-identifiers": { "level": "warning" }
      }
    }
  }
}
```

Rules at `error` level fail `az bicep build` and `az bicep lint`, so CI catches them before what-if.

## CLI essentials

```bash
az bicep upgrade                                   # Bicep CLI bundled with az
az bicep lint --file infra/main.bicep              # linter only
az bicep build --file infra/main.bicep             # compile to ARM JSON (also lints)
az bicep build-params --file infra/main.prod.bicepparam
az bicep decompile --file exported-template.json   # ARM JSON -> Bicep (review the output; it is a starting point)
az bicep format --file infra/main.bicep
```

## What-if before every change

```bash
az deployment group what-if -g rg-orders-prod -f infra/main.bicep -p infra/main.prod.bicepparam
# machine-readable, e.g. to block a PR when anything is deleted
az deployment group what-if -g rg-orders-prod -f infra/main.bicep -p infra/main.prod.bicepparam --no-pretty-print \
  --query "changes[?changeType=='Delete'].resourceId"
# confirm interactively, then deploy
az deployment group create -g rg-orders-prod -f infra/main.bicep -p infra/main.prod.bicepparam --confirm-with-what-if
```

Change types: Create, Delete, Modify, Ignore, NoChange, Deploy (and Unsupported). What-if can show noise for properties
the resource provider normalises; learn your stack's noise and treat new Delete/Modify entries as the signal.

Scopes: `az deployment sub|mg|tenant what-if/create` for templates with `targetScope = 'subscription'` etc.

## Deployment stacks

A deployment stack manages a set of resources as a unit: it can delete resources you remove from the template and can
deny changes made outside the template.

```bash
# --action-on-unmanage: detachAll | deleteResources | deleteAll
# --deny-settings-mode: none | denyDelete | denyWriteAndDelete
az stack group create --name orders-prod -g rg-orders-prod \
  --template-file infra/main.bicep --parameters infra/main.prod.bicepparam \
  --action-on-unmanage detachAll \
  --deny-settings-mode denyWriteAndDelete \
  --deny-settings-excluded-principals <pipeline-sp-object-id>
az stack group list -g rg-orders-prod -o table
az stack group delete --name orders-prod -g rg-orders-prod --action-on-unmanage detachAll
```

- `detachAll` is the safe default while adopting stacks; switch to `deleteResources` once the template is the source of
  truth (removing a resource from the template then deletes it in Azure).
- Deny settings stop portal drift; exclude the deployment identity and a break-glass group.

## azd (Azure Developer CLI)

```
azure.yaml            # services: name, project path, language, host (function | containerapp | appservice)
infra/main.bicep      # provisioned by azd provision
infra/main.parameters.json or main.bicepparam
```

```bash
azd init --template <template>     # or azd init in an existing repo
azd up                             # provision (Bicep) + deploy (code)
azd provision --preview            # what-if style preview
azd deploy api                     # code only
azd pipeline config                # creates GitHub Actions/Azure Pipelines with federated credentials
```

azd maps services to resources with the `azd-service-name` tag on the resource (as in the templates). Outputs of
`main.bicep` become environment values (`azd env get-values`).

## GitHub Actions: lint and what-if on PR, deploy on merge

```yaml
name: infra
on:
  pull_request:
    paths: ["infra/**"]
  push:
    branches: [main]
    paths: ["infra/**"]

permissions:
  id-token: write
  contents: read
  pull-requests: write

jobs:
  validate:
    runs-on: ubuntu-latest
    environment: ${{ github.event_name == 'push' && 'production' || 'preview' }}
    steps:
      - uses: actions/checkout@v4
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - name: Lint
        run: az bicep lint --file infra/main.bicep
      - name: What-if
        run: az deployment group what-if -g rg-orders-prod -f infra/main.bicep -p infra/main.prod.bicepparam
      - name: Deploy
        if: github.event_name == 'push'
        run: az deployment group create -g rg-orders-prod -f infra/main.bicep -p infra/main.prod.bicepparam --name "gh-${{ github.run_id }}"
```

The official `azure/bicep-deploy` action (check its README for the current major version) is an alternative to raw CLI steps and supports deployments and stacks with a
what-if `operation`. The deploying identity needs **Contributor** on the resource group, plus **Role Based Access
Control Administrator** (constrained to the roles the template assigns) if the template creates role assignments. Avoid
Owner.

## Azure Pipelines

```yaml
- task: AzureCLI@2
  displayName: What-if
  inputs:
    azureSubscription: sc-orders-prod      # workload identity federation service connection
    scriptType: bash
    scriptLocation: inlineScript
    inlineScript: |
      az bicep lint --file infra/main.bicep
      az deployment group what-if -g rg-orders-prod -f infra/main.bicep -p infra/main.prod.bicepparam

- task: AzureResourceManagerTemplateDeployment@3
  displayName: Deploy
  inputs:
    deploymentScope: Resource Group
    azureResourceManagerConnection: sc-orders-prod
    action: Create Or Update Resource Group
    resourceGroupName: rg-orders-prod
    location: westeurope
    csmFile: infra/main.bicep
    csmParametersFile: infra/main.prod.bicepparam
    deploymentMode: Incremental
```

Never use `Complete` deployment mode on a shared resource group; use deployment stacks for managed deletions.

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `RoleAssignmentExists` | Name not deterministic, or the same assignment created elsewhere | `guid(scope.id, principalId, roleId)` name; import or remove the duplicate |
| `PrincipalNotFound` | New identity not yet replicated | `principalType: 'ServicePrincipal'` on the assignment |
| `InvalidTemplateDeployment` with a policy name | Azure Policy denied a property | Read the policy; fix the property (often TLS, public access, tags, location) |
| `AuthorizationFailed` on roleAssignments/write | Deployer lacks RBAC admin rights | Grant Role Based Access Control Administrator with a condition |
| Storage `KeyBasedAuthenticationNotPermitted` | `allowSharedKeyAccess: false` but something still uses keys | Switch that consumer to identity-based settings (`__accountName`, `__credential`) |
