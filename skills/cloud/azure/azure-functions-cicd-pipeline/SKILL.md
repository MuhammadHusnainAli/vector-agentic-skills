---
name: azure-functions-cicd-pipeline
description: "Build CI/CD pipelines that test, package and deploy Python Azure Function Apps: GitHub Actions with azure/login@v3 OIDC (federated credential on a user-assigned managed identity or app registration, id-token: write) and Azure/functions-action@v1 (remote-build for Flex Consumption, scm-do-build/oryx and slot-name for Premium/Dedicated), Azure Pipelines with AzureFunctionApp@2 (isFlexConsumption), workload identity federation service connections, deployment jobs bound to environments with approvals, build-once promote-many across dev/test/prod, smoke tests, slot swaps, rollback, and infrastructure deployment with Bicep or azd pipeline config. Generates complete workflow YAML and lints existing pipelines for publish profiles, missing OIDC permissions, outdated actions, Flex-incompatible settings, legacy tasks, missing tests and environments, echoed secrets and Python version drift. Use when automating Function App deployments from GitHub or Azure DevOps, or reviewing a pipeline that deploys one."
metadata:
  category: cloud
  subcategory: azure
  version: "1.0.0"
---

# Azure Functions CI/CD Pipeline

A Function App pipeline that "works" can still be a liability. A publish profile secret can deploy to production from
any branch, an old `azure/login` version can break on a runner update, Flex Consumption ignores `scm-do-build` settings
copied from an old sample, and deploying straight to production with no environment means no approvals and no history.
This skill builds pipelines that log in with OIDC, build once on Linux, run tests, deploy through protected environments
and smoke-test the result. It also lints existing pipelines for these problems.

## Trigger Conditions

Activate this skill when the user:
- Sets up GitHub Actions or Azure Pipelines to deploy a Function App
- Migrates a pipeline from publish profiles or client secrets to OIDC / workload identity federation
- Moves an app to Flex Consumption and the pipeline breaks, or adds slots and swaps on Premium
- Promotes one build through dev, test and prod with approvals
- Reviews a pipeline YAML that deploys Azure Functions

Manual and scripted deployments: [azure-functions-cli-deployment](../azure-functions-cli-deployment/SKILL.md).
Infrastructure as code: [azure-bicep-iac-writer](../azure-bicep-iac-writer/SKILL.md). Identity design:
[azure-identity-rbac-designer](../azure-identity-rbac-designer/SKILL.md).

## Choosing the Setup

| Decision | Recommended | Avoid |
|----------|-------------|-------|
| Pipeline platform | Where the code lives: GitHub Actions for GitHub repos, Azure Pipelines for Azure Repos | Mirroring repos to use the other one |
| Azure login | OIDC: federated credential on a user-assigned managed identity (or app registration) | Publish profiles, client secrets in `AZURE_CREDENTIALS` |
| Deploy role | Website Contributor scoped to the function app (plus a role for IaC if the pipeline provisions) | Contributor/Owner on the subscription |
| Build | `ubuntu-latest`; remote build (Flex) or `pip install --target .python_packages/lib/site-packages` on Linux | Windows/macOS runners for Python packages |
| GitHub deploy action | `Azure/functions-action@v1` | `az functionapp deployment source config-zip` with keys |
| Azure DevOps task | `AzureFunctionApp@2` (`isFlexConsumption: true` on Flex) | `AzureFunctionApp@1`, `AzureRmWebAppDeployment` |
| Promotion | Build once, upload artifact, deploy the same artifact per environment | Rebuilding per environment |
| Release safety | Environments with required reviewers, smoke test, slot swap (Premium) | Direct deploy to production on every push |

## functions-action inputs by plan

| Input | Flex Consumption | Premium / Dedicated |
|-------|------------------|---------------------|
| `app-name`, `package` | yes | yes |
| `remote-build: true` | yes (Flex only) | no |
| `scm-do-build-during-deployment`, `enable-oryx-build` | not supported | yes, for remote build |
| `slot-name` | not supported | yes |
| `respect-funcignore: true` | yes | yes |
| `sku: flexconsumption` | only with a publish profile (avoid) | no |

## GitHub Actions (Flex Consumption, OIDC)

```yaml
name: Deploy Azure Functions
on:
  push:
    branches: [main]
permissions:
  contents: read
env:
  AZURE_FUNCTIONAPP_NAME: func-orders-prod
  PYTHON_VERSION: '3.13'
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: actions/setup-python@v6
        with:
          python-version: ${{ env.PYTHON_VERSION }}
      - run: pip install -r requirements.txt pytest && python -m pytest -q
      - run: zip -r release.zip . -x '.git/*' '.venv/*' 'tests/*' 'local.settings.json'
      - uses: actions/upload-artifact@v7
        with: { name: function-app, path: release.zip }
  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment: production
    permissions:
      id-token: write
      contents: read
    steps:
      - uses: actions/download-artifact@v8
        with: { name: function-app }
      - uses: azure/login@v3
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - uses: Azure/functions-action@v1
        with:
          app-name: ${{ env.AZURE_FUNCTIONAPP_NAME }}
          package: release.zip
          remote-build: true
```

Multi-environment, Premium slot + swap, and monorepo variants: [references/github-actions.md](references/github-actions.md).

## Azure Pipelines (Flex Consumption)

```yaml
- task: AzureFunctionApp@2
  inputs:
    azureSubscription: sc-orders-prod        # workload identity federation service connection
    appType: functionAppLinux
    isFlexConsumption: true
    appName: func-orders-prod
    package: $(Pipeline.Workspace)/drop/$(Build.BuildId).zip
```

Run it inside a `deployment:` job with `environment: production`. Full multi-stage YAML:
[references/azure-pipelines.md](references/azure-pipelines.md).

## OIDC Setup (once per environment)

```bash
az identity create --name id-gh-orders-prod --resource-group rg-orders-prod
CLIENT_ID=$(az identity show -n id-gh-orders-prod -g rg-orders-prod --query clientId -o tsv)
PRINCIPAL_ID=$(az identity show -n id-gh-orders-prod -g rg-orders-prod --query principalId -o tsv)
APP_ID=$(az functionapp show -n func-orders-prod -g rg-orders-prod --query id -o tsv)
az role assignment create --assignee-object-id "$PRINCIPAL_ID" --assignee-principal-type ServicePrincipal \
  --role "Website Contributor" --scope "$APP_ID"
az identity federated-credential create --identity-name id-gh-orders-prod --resource-group rg-orders-prod \
  --name gh-production --issuer https://token.actions.githubusercontent.com \
  --subject repo:contoso/orders:environment:production --audiences api://AzureADTokenExchange
```

Store `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` as environment variables (not secrets; they aren't
sensitive). Subjects, Azure DevOps service connections and `azd pipeline config`:
[references/identity-and-environments.md](references/identity-and-environments.md).

## Workflow

```
1. IDENTITY  -> deploy identity per environment, federated credential (environment subject), least-privilege role
2. GENERATE  -> scripts/gen_functions_workflow.py for the target platform and plan
3. BUILD     -> ubuntu runner, pinned Python = app runtime, tests, package (host.json at zip root)
4. DEPLOY    -> per environment, protected by approvals; Flex remote-build, Premium slot + swap
5. VERIFY    -> smoke test /api/health, check function count, watch failures in Application Insights
6. ROLLBACK  -> redeploy previous artifact or swap back; keep artifacts for N releases
7. LINT      -> scripts/functions_workflow_lint.py in PR checks for pipeline changes
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| AFP001 | high | Publish profile used |
| AFP002 | high | `azure/login` without `id-token: write` |
| AFP003 | medium | Login with a client secret instead of OIDC |
| AFP004 | medium | `azure/login@v1`/`@v2` (current: v3) |
| AFP005 | medium | Action not pinned (no ref, `@main`, `@master`) |
| AFP006 | high | `remote-build` combined with scm/oryx build settings |
| AFP007 | high | Flex deployment with scm/oryx settings or slots |
| AFP008 | high | `AzureFunctionApp@1` (legacy; no Flex support) |
| AFP009 | medium | No test step before deploy |
| AFP010 | medium | Deploy job without an environment |
| AFP011 | high | Secret echoed to the log |
| AFP012 | medium | Pipeline Python version differs from the app runtime |
| AFP013 | medium | Python packages built on Windows/macOS runners |

## Output

A complete pipeline YAML file, the one-time identity setup commands, required variables, the environment protection to
configure, and lint findings for existing pipelines.

## Scripts

`scripts/gen_functions_workflow.py` generates a GitHub Actions workflow or Azure Pipelines YAML.

```bash
python scripts/gen_functions_workflow.py --target github --app func-orders-prod > .github/workflows/deploy-functions.yml
python scripts/gen_functions_workflow.py --target azure-pipelines --app func-orders-prod --plan premium \
  --slot staging --rg rg-orders-prod --service-connection sc-orders-prod > azure-pipelines.yml
python scripts/gen_functions_workflow.py --target github --app func-orders-prod --verify   # self-lint
```

Options: `--python` (3.11-3.14), `--plan flex|premium|dedicated`, `--slot` (not on Flex), `--package-path`, `--branch`,
`--environment`. Exit 0 generated, 1 self-verification failed, 2 bad arguments.

`scripts/functions_workflow_lint.py` reports AFP001-AFP013 for GitHub Actions or Azure Pipelines files.

```bash
python scripts/functions_workflow_lint.py .github/workflows/ --python 3.13 --plan flex
python scripts/functions_workflow_lint.py azure-pipelines.yml --json
```

Exit 0 clean, 1 high/medium findings, 2 unreadable file or not a pipeline.

## Additional Resources

| File | Content |
|------|---------|
| [github-actions.md](references/github-actions.md) | Full workflows: Flex, multi-environment promotion, Premium slot + swap, monorepo, IaC + app |
| [azure-pipelines.md](references/azure-pipelines.md) | Multi-stage YAML with AzureFunctionApp@2, environments, slots, templates |
| [identity-and-environments.md](references/identity-and-environments.md) | OIDC subjects, managed identity vs app registration, service connections, approvals, azd pipeline config |
