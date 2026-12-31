---
name: azure-cli-tooling-guide
description: "Install, authenticate and script the Azure command-line tools correctly: Azure CLI (az) with every login method (browser, device code, service principal with certificate, managed identity, OIDC federated token in CI), subscriptions and defaults, --output and JMESPath --query, extensions, az bicep, az rest and idempotent scripts; bash vs PowerShell quoting on Windows; Azure PowerShell (Az module) equivalents; Azure Developer CLI (azd init/up/provision/deploy/down, environments, azure.yaml, pipeline config); and Azure Functions Core Tools (func) install and commands. Lints .sh and .ps1 scripts for inline secrets, password logins, missing strict mode, unpinned subscriptions, unquoted variables, jq where --query fits and legacy flags like --consumption-plan-location. Use when writing or reviewing az/azd/func/PowerShell commands or scripts, setting up a workstation or CI runner for Azure, or when Azure CLI commands fail because of login, subscription, quoting or output parsing."
metadata:
  category: cloud
  subcategory: azure
  version: "1.0.0"
---

# Azure CLI and Tooling Guide

Most broken Azure scripts fail for boring reasons: the wrong subscription was active, a value with spaces was split by
the shell, JSON was scraped with `grep`, a secret was pasted on the command line and landed in shell history and CI logs,
or a username/password login stopped working the day MFA was enforced. This skill sets up `az`, `azd`, `func` and Azure
PowerShell properly and writes scripts that are safe to rerun, on bash and on PowerShell.

## Trigger Conditions

Activate this skill when the user:
- Installs or upgrades az, azd, func or the Az PowerShell module, or sets up a CI runner for Azure
- Can't log in, is on the wrong tenant/subscription, or hits "AADSTS" errors from the CLI
- Writes or reviews a bash or PowerShell script that calls az, azd or func
- Needs to parse CLI output (`--query`, `--output tsv`) or call an API the CLI lacks (`az rest`)
- Asks for the PowerShell equivalent of an az command, or vice versa

Bigger picture of which tool to use for what: [azure-cloud-master](../azure-cloud-master/SKILL.md).

## Install and Upgrade

| Tool | Windows | macOS | Linux | Upgrade / check |
|------|---------|-------|-------|-----------------|
| Azure CLI | `winget install -e --id Microsoft.AzureCLI` | `brew install azure-cli` | Microsoft apt/dnf repo (`curl -sL https://aka.ms/InstallAzureCLIDeb \| sudo bash` on Debian/Ubuntu) | `az upgrade`, `az version` |
| Azure Developer CLI | `winget install microsoft.azd` | `brew tap azure/azd && brew install azd` | `curl -fsSL https://aka.ms/install-azd.sh \| bash` | `azd version` |
| Functions Core Tools v4 | `winget install Microsoft.Azure.FunctionsCoreTools` or `npm i -g azure-functions-core-tools@4` | `brew tap azure/functions && brew install azure-functions-core-tools@4` | Microsoft apt repo (`azure-functions-core-tools-4`) or npm | `func --version` (4.17.x stable as of Dec 2026) |
| Az PowerShell | `Install-Module Az -Scope CurrentUser -Repository PSGallery` | same in `pwsh` | same in `pwsh` | `Update-Module Az` |
| Bicep | `az bicep install` | same | same | `az bicep upgrade` |

## Authentication: Pick the Method for the Context

| Context | Command | Notes |
|---------|---------|-------|
| Developer workstation | `az login` (browser, WAM broker on Windows) then pick subscription | `az login --tenant <tenant-id>` for guest tenants |
| Headless / SSH / container | `az login --use-device-code` | Code shown in terminal |
| CI with OIDC (GitHub/Azure Pipelines) | `azure/login@v3` or `AzureCLI@2` with workload identity federation | No secret stored anywhere |
| CI with OIDC, plain shell | `az login --service-principal -u <client-id> -t <tenant-id> --federated-token "$TOKEN"` | Token from the CI platform's OIDC endpoint |
| Azure VM / Container Apps / Functions / Cloud Shell | `az login --identity` (add `--client-id` / `--resource-id` for user-assigned in recent CLI versions; check `az login --help`) | Managed identity |
| Service principal (last resort) | `az login --service-principal -u <app-id> --certificate cert.pem -t <tenant>` | Prefer certificate over secret; rotate |
| Never | `az login -u user@contoso.com -p ...` | Username/password (ROPC) fails with MFA, which Entra now enforces for Azure management |

After login, always pin the subscription:

```bash
az account set --subscription "<subscription-id>"
az account show --query "{name:name, id:id, tenant:tenantId}" -o table
az config set defaults.group=rg-orders-dev defaults.location=westeurope   # per-user defaults, optional
```

## Output and Queries

- `--output json` (default) for scripts that feed other tools, `tsv` for shell variables, `table` for humans, `none` to
  silence mutating commands.
- `--query` uses JMESPath and runs client-side: `az functionapp list --query "[?state=='Running'].{name:name, rg:resourceGroup}" -o table`.
- Single value into a variable: `id=$(az identity show -g rg -n id-orders --query principalId -o tsv)`.
- Prefer `--query` over piping to `jq`: one less dependency and it works the same in PowerShell.

## Writing Idempotent Scripts

1. bash: `set -euo pipefail` at the top; PowerShell: `$ErrorActionPreference = 'Stop'` and check `$LASTEXITCODE` after
   each native `az` call (PowerShell does not stop on a non-zero exit code of a native command unless
   `$PSNativeCommandUseErrorActionPreference = $true` in PowerShell 7.3+).
2. `az account set --subscription` before any create/update/delete, or pass `--subscription` per command.
3. Most `create` commands are upserts (`az group create`, `az storage account create`, `az functionapp config appsettings set`);
   for ones that aren't, guard with `az <thing> show ... 2>/dev/null || az <thing> create ...`.
4. Quote every variable; keep names in variables at the top; derive unique names deterministically.
5. Never put secrets on the command line. Read them from Key Vault (`az keyvault secret show --query value -o tsv`) at
   use-time, pass via files or environment, or better, use managed identity and RBAC so no secret exists.
6. Prefer declarative Bicep for anything beyond bootstrap ([azure-bicep-iac-writer](../azure-bicep-iac-writer/SKILL.md)).

## Bash vs PowerShell (the Windows trap)

| Topic | bash | PowerShell |
|-------|------|-----------|
| Line continuation | `\` | backtick `` ` `` (or splatting) |
| Variables | `rg="rg-app"`; use `"$rg"` | `$rg = "rg-app"`; use `$rg` |
| Command substitution | `id=$(az ... -o tsv)` | `$id = az ... -o tsv` |
| JMESPath with quotes | `--query "[?name=='app'].id"` | `--query "[?name=='app'].id"` works; nested double quotes need escaping |
| JSON args | `--settings '{"a":1}'` or `@file.json` | Use `@file.json`; inline JSON quoting differs between PowerShell 5.1 and 7.3+ |
| Strict mode | `set -euo pipefail` | `$ErrorActionPreference='Stop'` + `$LASTEXITCODE` checks |
| Null device | `/dev/null` | `$null` |

Git Bash on Windows rewrites arguments that look like paths (`/subscriptions/...` becomes `C:/Program Files/Git/subscriptions/...`).
Set `MSYS_NO_PATHCONV=1` for scripts that pass resource IDs, or use PowerShell.

## Azure Developer CLI in Two Minutes

```bash
azd auth login                                    # or: azd auth login --use-device-code
azd init -t functions-quickstart-python-http-azd  # template with azure.yaml + infra/ (Bicep)
azd env new dev && azd env set AZURE_LOCATION westeurope
azd up                                            # provision (Bicep) + deploy (code)
azd deploy                                        # code only
azd pipeline config                               # GitHub Actions / Azure Pipelines with federated credentials
azd down --purge                                  # delete everything, purge soft-deleted Key Vaults
```

More: [references/azd-func-and-powershell.md](references/azd-func-and-powershell.md).

## Workflow

```
1. TOOLS    -> install/upgrade az, azd, func, Bicep; verify versions
2. AUTH     -> pick the login method for the context (table above); pin tenant + subscription
3. WRITE    -> strict mode, variables, quoting, --query/-o tsv, upserts or show-or-create guards
4. SECRETS  -> none on the command line; Key Vault or managed identity
5. LINT     -> scripts/az_script_lint.py on every .sh/.ps1
6. PROMOTE  -> move long-lived provisioning into Bicep/azd and run it from a pipeline
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| AZC001 | high | Secret on the command line: `--password`/`--client-secret`/`-p` values, connection strings with `AccountKey=`, SAS signatures |
| AZC002 | high | `az login -u/--username ... -p/--password` (ROPC, blocked by MFA) |
| AZC003 | medium | bash script without `set -e` / `set -euo pipefail`; PowerShell without `$ErrorActionPreference = 'Stop'` |
| AZC004 | medium | Mutating az commands with no `az account set` and no `--subscription` |
| AZC005 | medium | `az` output captured into a variable without `-o tsv/json` (default output may be changed by `az config`) |
| AZC006 | medium | New Linux function app with `--consumption-plan-location` or plan SKU `Y1`; use `--flexconsumption-location` |
| AZC007 | low | Unquoted `$VAR` expansion in az arguments (bash) |
| AZC008 | low | `az ... \| jq` where `--query` would do |
| AZC009 | low | `az ad sp create-for-rbac` with a secret; prefer federated credentials or managed identity |

## Output

Working commands for the user's shell, a reviewed script with findings by code, and the login method to use in each
environment.

## Scripts

`scripts/az_script_lint.py` lints bash (`.sh`, `.bash`) and PowerShell (`.ps1`) scripts that call az for the review codes above.

```bash
python scripts/az_script_lint.py deploy.sh
python scripts/az_script_lint.py infra/ --json
```

Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable input.

## Additional Resources

| File | Content |
|------|---------|
| [az-cli-reference.md](references/az-cli-reference.md) | Login details, subscriptions, extensions, JMESPath recipes, az rest, configuration, troubleshooting |
| [azd-func-and-powershell.md](references/azd-func-and-powershell.md) | azd workflow and azure.yaml, Core Tools commands, Az PowerShell equivalents table |
| [script-templates.md](references/script-templates.md) | Lint-clean bash and PowerShell script skeletons |
