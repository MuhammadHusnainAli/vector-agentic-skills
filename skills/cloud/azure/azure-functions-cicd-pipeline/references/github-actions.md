# GitHub Actions Workflows for Azure Functions

All examples: Python app, OIDC login, `ubuntu-latest`. Generate a starting point with
`python ../scripts/gen_functions_workflow.py --target github --app <name>`.

## Build once, promote through environments

```yaml
name: Functions release

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: functions-release
  cancel-in-progress: false

env:
  PYTHON_VERSION: '3.13'

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: actions/setup-python@v6
        with:
          python-version: ${{ env.PYTHON_VERSION }}
          cache: pip
      - run: pip install -r requirements.txt -r requirements-dev.txt
      - run: python -m ruff check . && python -m pytest -q --junitxml=test-results.xml
      - run: zip -r release.zip . -x '.git/*' '.venv/*' 'tests/*' 'local.settings.json' '__pycache__/*'
      - uses: actions/upload-artifact@v7
        with:
          name: function-app
          path: release.zip
          retention-days: 30            # keeps rollback packages

  deploy:
    needs: build
    strategy:
      max-parallel: 1
      matrix:
        environment: [dev, test, production]   # each waits for its environment's protection rules
    runs-on: ubuntu-latest
    environment:
      name: ${{ matrix.environment }}
    permissions:
      id-token: write
      contents: read
    steps:
      - uses: actions/download-artifact@v8
        with:
          name: function-app
      - uses: azure/login@v3
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}          # environment-level variables differ per environment
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - uses: Azure/functions-action@v1
        with:
          app-name: ${{ vars.FUNCTIONAPP_NAME }}
          package: release.zip
          remote-build: true
      - name: Smoke test
        run: curl -fsS --retry 5 --retry-delay 10 "https://${{ vars.FUNCTIONAPP_NAME }}.azurewebsites.net/api/health"
```

A matrix with `max-parallel: 1` runs environments in order; for strict "prod only after test passed" separate the
environments into chained jobs (`deploy-test`, `deploy-prod` with `needs:`).

## Premium: deploy to a slot, smoke test, swap

```yaml
  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment: production
    permissions:
      id-token: write
      contents: read
    steps:
      - uses: actions/download-artifact@v8
        with:
          name: function-app
      - uses: azure/login@v3
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - uses: Azure/functions-action@v1
        with:
          app-name: func-orders-prod
          package: release.zip
          slot-name: staging
          scm-do-build-during-deployment: true
          enable-oryx-build: true
      - run: curl -fsS --retry 5 --retry-delay 10 https://func-orders-prod-staging.azurewebsites.net/api/health
      - run: az functionapp deployment slot swap -g rg-orders-prod -n func-orders-prod --slot staging --target-slot production
```

The deploy identity needs Website Contributor on the app (slots are child resources and inherit the scope).

## Prebuilt package (no remote build)

When the build needs private packages or system libraries not available to remote build:

```yaml
      - run: pip install -r requirements.txt --target ".python_packages/lib/site-packages"
      - run: zip -r release.zip . -x '.git/*' '.venv/*' 'tests/*'
# deploy step: omit remote-build (Flex) / scm-do-build (Premium)
```

The runner must be Linux with the same Python minor version as the app.

## Monorepo with several function apps

```yaml
on:
  push:
    branches: [main]
    paths: ['services/orders/**', '.github/workflows/orders.yml']
env:
  AZURE_FUNCTIONAPP_PACKAGE_PATH: services/orders
# build steps use: working-directory: ${{ env.AZURE_FUNCTIONAPP_PACKAGE_PATH }}
```

## Infrastructure and app in one workflow

```yaml
  infra:
    runs-on: ubuntu-latest
    environment: production
    permissions:
      id-token: write
      contents: read
    steps:
      - uses: actions/checkout@v6
      - uses: azure/login@v3
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - run: |
          az deployment group what-if -g rg-orders-prod -f infra/main.bicep -p infra/main.prod.bicepparam
          az deployment group create -g rg-orders-prod -f infra/main.bicep -p infra/main.prod.bicepparam
  deploy:
    needs: [build, infra]
```

The infra identity needs Contributor (and Role Based Access Control Administrator, constrained to specific roles, if
the template assigns roles) on the resource group; keep it separate from the app-deploy identity. Bicep authoring:
[azure-bicep-iac-writer](../../azure-bicep-iac-writer/SKILL.md).

## Rollback

Re-run the deploy job of the last good workflow run (it downloads that run's artifact), or `workflow_dispatch` with a
run id input that downloads a specific artifact using `actions/download-artifact` with `run-id` and `github-token`.

## Hardening checklist

- Top-level `permissions: contents: read`; `id-token: write` only on deploy jobs.
- Pin actions to release tags (or SHAs for third-party actions); enable Dependabot for `github-actions`.
- Federated credential subject per environment (`repo:org/repo:environment:production`), not per branch.
- Required reviewers and branch restrictions on the production environment.
- No `pull_request_target` workflows that deploy; PRs from forks never get `id-token`.
