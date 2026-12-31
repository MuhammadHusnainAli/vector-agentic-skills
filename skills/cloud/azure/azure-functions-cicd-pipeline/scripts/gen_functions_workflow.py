#!/usr/bin/env python3
"""Generate a CI/CD pipeline for a Python Azure Function App: GitHub Actions or Azure Pipelines.

Output follows current Microsoft guidance (Dec 2026):
  GitHub Actions   actions/checkout@v6, actions/setup-python@v6, upload/download-artifact, azure/login@v3 with OIDC
                   (permissions id-token: write), Azure/functions-action@v1; build -> test -> deploy jobs, deploy job
                   bound to a GitHub environment; Flex uses remote-build, Premium uses scm-do-build-during-deployment
                   or a slot deploy + swap.
  Azure Pipelines  UsePythonVersion@0, pytest, ArchiveFiles@2, PublishPipelineArtifact@1, AzureFunctionApp@2 with
                   isFlexConsumption for Flex, deployment job bound to an environment, a workload-identity
                   service connection.

The generated file passes functions_workflow_lint.py (--verify runs it).

Usage:
    python gen_functions_workflow.py --target github --app func-orders-prod > .github/workflows/deploy-functions.yml
    python gen_functions_workflow.py --target azure-pipelines --app func-orders-prod --plan premium --slot staging \
        --service-connection sc-orders-prod > azure-pipelines.yml
    python gen_functions_workflow.py --target github --app func-orders-prod --package-path src --verify

Exit codes: 0 generated, 1 generated output failed self-verification, 2 bad arguments.
"""

import argparse
import importlib.util
import os
import re
import sys
import tempfile

GA_PYTHON = ("3.11", "3.12", "3.13", "3.14")


def github(a):
    pkg = a.package_path.rstrip("/") or "."
    req = "requirements.txt" if pkg == "." else f"{pkg}/requirements.txt"
    L = [
        "name: Deploy Azure Functions",
        "",
        "on:",
        "  push:",
        f"    branches: [{a.branch}]",
        "  workflow_dispatch:",
        "",
        "permissions:",
        "  contents: read",
        "",
        "concurrency:",
        f"  group: deploy-{a.app}",
        "  cancel-in-progress: false",
        "",
        "env:",
        f"  AZURE_FUNCTIONAPP_NAME: {a.app}",
        f"  AZURE_FUNCTIONAPP_PACKAGE_PATH: {pkg}",
        f"  PYTHON_VERSION: '{a.python}'",
        "",
        "jobs:",
        "  build:",
        "    runs-on: ubuntu-latest",
        "    steps:",
        "      - uses: actions/checkout@v6",
        "      - uses: actions/setup-python@v6",
        "        with:",
        "          python-version: ${{ env.PYTHON_VERSION }}",
        "          cache: pip",
        "      - name: Install dependencies",
        f"        run: pip install -r {req} pytest",
        "      - name: Test",
        "        run: python -m pytest -q",
        "      - name: Package",
        "        working-directory: ${{ env.AZURE_FUNCTIONAPP_PACKAGE_PATH }}",
        "        run: zip -r \"$GITHUB_WORKSPACE/release.zip\" . -x '.git/*' '.venv/*' 'tests/*' 'local.settings.json' '__pycache__/*'",
        "      - uses: actions/upload-artifact@v7",
        "        with:",
        "          name: function-app",
        "          path: release.zip",
        "",
        "  deploy:",
        "    needs: build",
        "    runs-on: ubuntu-latest",
        "    environment:",
        f"      name: {a.environment}",
        "    permissions:",
        "      id-token: write",
        "      contents: read",
        "    steps:",
        "      - uses: actions/download-artifact@v8",
        "        with:",
        "          name: function-app",
        "      - name: Azure login (OIDC)",
        "        uses: azure/login@v3",
        "        with:",
        "          client-id: ${{ vars.AZURE_CLIENT_ID }}",
        "          tenant-id: ${{ vars.AZURE_TENANT_ID }}",
        "          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}",
        "      - name: Deploy",
        "        uses: Azure/functions-action@v1",
        "        with:",
        "          app-name: ${{ env.AZURE_FUNCTIONAPP_NAME }}",
        "          package: release.zip",
    ]
    if a.plan == "flex":
        L.append("          remote-build: true")
    else:
        L.append("          scm-do-build-during-deployment: true")
        L.append("          enable-oryx-build: true")
        if a.slot:
            L.append(f"          slot-name: {a.slot}")
    if a.plan == "premium" and a.slot:
        L += [
            "      - name: Smoke test slot",
            f"        run: curl -fsS --retry 5 --retry-delay 10 \"https://{a.app}-{a.slot}.azurewebsites.net/api/health\"",
            "      - name: Swap to production",
            f"        run: az functionapp deployment slot swap --name {a.app} --resource-group {a.rg} --slot {a.slot} --target-slot production",
        ]
    else:
        L += [
            "      - name: Smoke test",
            f"        run: curl -fsS --retry 5 --retry-delay 10 \"https://{a.app}.azurewebsites.net/api/health\"",
        ]
    return "\n".join(L) + "\n"


def azure_pipelines(a):
    pkg = a.package_path.rstrip("/") or "."
    root = "$(System.DefaultWorkingDirectory)" if pkg == "." else f"$(System.DefaultWorkingDirectory)/{pkg}"
    L = [
        "trigger:",
        "  branches:",
        f"    include: [{a.branch}]",
        "",
        "variables:",
        f"  azureSubscription: {a.service_connection}",
        f"  functionAppName: {a.app}",
        f"  pythonVersion: '{a.python}'",
        f"  workingDirectory: {root}",
        "  vmImageName: ubuntu-latest",
        "",
        "stages:",
        "  - stage: Build",
        "    jobs:",
        "      - job: Build",
        "        pool:",
        "          vmImage: $(vmImageName)",
        "        steps:",
        "          - task: UsePythonVersion@0",
        "            inputs:",
        "              versionSpec: $(pythonVersion)",
        "          - bash: |",
        "              pip install -r requirements.txt pytest",
        "              python -m pytest -q",
        "            workingDirectory: $(workingDirectory)",
        "            displayName: Install and test",
    ]
    L += [
        "          - bash: pip install --target=\"./.python_packages/lib/site-packages\" -r requirements.txt",
        "            workingDirectory: $(workingDirectory)",
        "            displayName: Install packages into the deployment folder (Linux agent)",
    ]
    L += [
        "          - task: ArchiveFiles@2",
        "            inputs:",
        "              rootFolderOrFile: $(workingDirectory)",
        "              includeRootFolder: false",
        "              archiveType: zip",
        "              archiveFile: $(Build.ArtifactStagingDirectory)/$(Build.BuildId).zip",
        "              replaceExistingArchive: true",
        "          - task: PublishPipelineArtifact@1",
        "            inputs:",
        "              targetPath: $(Build.ArtifactStagingDirectory)/$(Build.BuildId).zip",
        "              artifact: drop",
        "",
        "  - stage: Deploy",
        "    dependsOn: Build",
        "    condition: succeeded()",
        "    jobs:",
        "      - deployment: Deploy",
        f"        environment: {a.environment}",
        "        pool:",
        "          vmImage: $(vmImageName)",
        "        strategy:",
        "          runOnce:",
        "            deploy:",
        "              steps:",
        "                - task: AzureFunctionApp@2",
        "                  inputs:",
        "                    azureSubscription: $(azureSubscription)",
        "                    appType: functionAppLinux",
        "                    appName: $(functionAppName)",
        "                    package: $(Pipeline.Workspace)/drop/$(Build.BuildId).zip",
    ]
    if a.plan == "flex":
        L += ["                    isFlexConsumption: true"]
    else:
        L += [f"                    runtimeStack: 'PYTHON|{a.python}'", "                    deploymentMethod: zipDeploy"]
        if a.slot:
            L += [
                "                    deployToSlotOrASE: true",
                f"                    resourceGroupName: {a.rg}",
                f"                    slotName: {a.slot}",
                "                - task: AzureAppServiceManage@0",
                "                  inputs:",
                "                    azureSubscription: $(azureSubscription)",
                "                    action: Swap Slots",
                f"                    webAppName: {a.app}",
                f"                    resourceGroupName: {a.rg}",
                f"                    sourceSlot: {a.slot}",
            ]
    return "\n".join(L) + "\n"


def verify(text, a):
    here = os.path.dirname(os.path.abspath(__file__))
    spec = importlib.util.spec_from_file_location("functions_workflow_lint", os.path.join(here, "functions_workflow_lint.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False, encoding="utf-8") as fh:
        fh.write(text)
        path = fh.name
    try:
        findings = mod.lint_file(path, python=a.python, plan=a.plan)
    finally:
        os.unlink(path)
    print(f"self-check: {len(findings)} finding(s) from functions_workflow_lint.py", file=sys.stderr)
    for f in findings:
        print(f"  {f['code']} [{f['severity']}] line {f['line']}: {f['message']}", file=sys.stderr)
    return not any(f["severity"] in ("high", "medium") for f in findings)


def main():
    ap = argparse.ArgumentParser(description="Generate a GitHub Actions or Azure Pipelines deployment for a Function App.")
    ap.add_argument("--target", choices=("github", "azure-pipelines"), default="github")
    ap.add_argument("--app", required=True, help="function app name")
    ap.add_argument("--rg", default="rg-functions", help="resource group (used for slot swaps)")
    ap.add_argument("--python", default="3.13", help="Python version (3.11-3.14)")
    ap.add_argument("--plan", choices=("flex", "premium", "dedicated"), default="flex")
    ap.add_argument("--slot", help="deploy to this slot and swap (premium/dedicated only)")
    ap.add_argument("--package-path", default=".", help="folder holding function_app.py and host.json")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--environment", default="production", help="GitHub/Azure DevOps environment for approvals")
    ap.add_argument("--service-connection", default="sc-azure-functions",
                    help="Azure Pipelines service connection (workload identity federation)")
    ap.add_argument("--verify", action="store_true", help="lint the output with functions_workflow_lint.py")
    a = ap.parse_args()

    if a.python not in GA_PYTHON:
        ap.error(f"--python must be one of {', '.join(GA_PYTHON)}")
    if a.slot and a.plan == "flex":
        ap.error("Flex Consumption has no deployment slots; use --plan premium or dedicated with --slot")
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,58}[A-Za-z0-9])?", a.app):
        ap.error(f"invalid function app name '{a.app}'")
    if a.plan == "dedicated":
        a.plan = "premium"   # same deployment shape

    text = github(a) if a.target == "github" else azure_pipelines(a)
    sys.stdout.write(text)
    if a.verify and not verify(text, a):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
