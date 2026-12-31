# Azure Pipelines for Azure Functions

Generate a starting point with `python ../scripts/gen_functions_workflow.py --target azure-pipelines --app <name>`.

## Multi-stage pipeline (build once, deploy per environment)

```yaml
trigger:
  branches:
    include: [main]

variables:
  pythonVersion: '3.13'
  vmImageName: ubuntu-latest

stages:
  - stage: Build
    jobs:
      - job: Build
        pool:
          vmImage: $(vmImageName)
        steps:
          - task: UsePythonVersion@0
            inputs:
              versionSpec: $(pythonVersion)
          - bash: |
              pip install -r requirements.txt pytest
              python -m pytest -q --junitxml=test-results.xml
            displayName: Test
          - task: PublishTestResults@2
            condition: succeededOrFailed()
            inputs:
              testResultsFiles: test-results.xml
          - bash: pip install --target="./.python_packages/lib/site-packages" -r requirements.txt
            displayName: Install packages into the deployment folder
          - task: ArchiveFiles@2
            inputs:
              rootFolderOrFile: $(System.DefaultWorkingDirectory)
              includeRootFolder: false
              archiveType: zip
              archiveFile: $(Build.ArtifactStagingDirectory)/$(Build.BuildId).zip
          - task: PublishPipelineArtifact@1
            inputs:
              targetPath: $(Build.ArtifactStagingDirectory)/$(Build.BuildId).zip
              artifact: drop

  - template: templates/deploy-functions.yml
    parameters: { environment: dev, serviceConnection: sc-orders-dev, appName: func-orders-dev }
  - template: templates/deploy-functions.yml
    parameters: { environment: production, serviceConnection: sc-orders-prod, appName: func-orders-prod }
```

`templates/deploy-functions.yml`:

```yaml
parameters:
  - name: environment
    type: string
  - name: serviceConnection
    type: string
  - name: appName
    type: string

stages:
  - stage: Deploy_${{ parameters.environment }}
    jobs:
      - deployment: Deploy
        environment: ${{ parameters.environment }}      # approvals and checks live on the environment
        pool:
          vmImage: ubuntu-latest
        strategy:
          runOnce:
            deploy:
              steps:
                - task: AzureFunctionApp@2
                  inputs:
                    azureSubscription: ${{ parameters.serviceConnection }}
                    appType: functionAppLinux
                    isFlexConsumption: true
                    appName: ${{ parameters.appName }}
                    package: $(Pipeline.Workspace)/drop/$(Build.BuildId).zip
                - bash: curl -fsS --retry 5 --retry-delay 10 "https://${{ parameters.appName }}.azurewebsites.net/api/health"
                  displayName: Smoke test
```

Exclude `tests/`, `.venv/` and `local.settings.json` from the archive by archiving a staging copy, or keep the function
app in its own folder (`rootFolderOrFile: $(System.DefaultWorkingDirectory)/src`).

## AzureFunctionApp@2 inputs

| Input | Values | Notes |
|-------|--------|-------|
| `azureSubscription` | service connection name | Workload identity federation |
| `appType` | `functionAppLinux`, `functionApp` | Python is always `functionAppLinux` |
| `isFlexConsumption` | `true` | Required for Flex apps |
| `appName` | app name | |
| `package` | zip or folder | `$(Pipeline.Workspace)/drop/...` in deployment jobs |
| `runtimeStack` | `PYTHON\|3.13` | Not needed on Flex (runtime is site config) |
| `deploymentMethod` | `auto`, `zipDeploy`, `runFromPackage` | Non-Flex only |
| `deployToSlotOrASE`, `resourceGroupName`, `slotName` | | Premium/Dedicated slots |
| `appSettings` | `-KEY value -KEY2 value2` | Prefer IaC for settings |

`AzureFunctionApp@1` is legacy: it can't deploy to Flex Consumption. Upgrade by changing the version and adding
`isFlexConsumption: true` for Flex apps.

## Slots and swap (Premium/Dedicated)

```yaml
- task: AzureFunctionApp@2
  inputs:
    azureSubscription: sc-orders-prod
    appType: functionAppLinux
    appName: func-orders-prod
    package: $(Pipeline.Workspace)/drop/$(Build.BuildId).zip
    deployToSlotOrASE: true
    resourceGroupName: rg-orders-prod
    slotName: staging
- bash: curl -fsS --retry 5 https://func-orders-prod-staging.azurewebsites.net/api/health
- task: AzureAppServiceManage@0
  inputs:
    azureSubscription: sc-orders-prod
    action: Swap Slots
    webAppName: func-orders-prod
    resourceGroupName: rg-orders-prod
    sourceSlot: staging
```

## Infrastructure stage

```yaml
- task: AzureCLI@2
  inputs:
    azureSubscription: sc-orders-prod-infra
    scriptType: bash
    scriptLocation: inlineScript
    inlineScript: |
      az deployment group create -g rg-orders-prod -f infra/main.bicep -p infra/main.prod.bicepparam
```

## Rollback

Re-run the deploy stage of an earlier successful run (it uses that run's artifact), or swap slots back. Set artifact
retention long enough to cover your rollback window.
