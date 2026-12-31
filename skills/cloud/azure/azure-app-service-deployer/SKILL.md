---
name: azure-app-service-deployer
description: "Deploy Python web apps, FastAPI first, to Azure App Service on Linux and run them safely: plans and SKUs (B1, S1, P0v3/P1v3, P0v4/P1v4), runtime stacks, the startup command (gunicorn with uvicorn workers, or auto-detection on Python 3.14), Oryx builds with SCM_DO_BUILD_DURING_DEPLOYMENT, and every deployment route: az webapp up, ZIP deploy with az webapp deploy, GitHub Actions with azure/webapps-deploy@v3 over OIDC, Azure Pipelines AzureWebApp@1, and custom containers from ACR pulled with managed identity. Covers deployment slots and swaps with slot settings, Health check, Always On, scale-out and autoscale, app settings with Key Vault references, managed identity, VNet integration, logging and Application Insights, custom domains and TLS, and disabling basic-auth publishing. Checks an exported site config for HTTPS-only off, old TLS, FTP, missing health check, a missing or --reload startup command, and plain-text secrets. Use when deploying or hardening a Python app on App Service."
metadata:
  category: cloud
  subcategory: azure
  version: "1.0.0"
---

# Azure App Service Deployer

App Service is the managed web host: you hand it code or a container, it runs it behind a load balancer with TLS, slots,
autoscale and built-in authentication. For Python it runs your app in a Linux container built from your repo by Oryx.
The failures are predictable: a FastAPI app started under Gunicorn's default sync worker (it is ASGI, not WSGI), no
dependencies installed because the build flag was off, a slot swap that carried the staging database setting into
production, secrets typed into app settings, and FTP plus basic-auth publishing left on. This skill deploys a Python app
with those settled and checks the live configuration.

## Trigger Conditions

Activate this skill when the user:
- Deploys a FastAPI, Flask or Django app to App Service (code or container)
- Chooses a plan/SKU, sets a startup command, or debugs "Application Error", 502/503 or `ModuleNotFoundError`
- Sets up deployment slots, swaps, GitHub Actions or Azure Pipelines for App Service
- Wants to harden App Service: HTTPS only, TLS, FTP, basic auth, Key Vault references, managed identity, VNet
- Shares output of `az webapp config show` / `az webapp config appsettings list` for review

Compare with Container Apps and Functions first: [azure-cloud-master](../azure-cloud-master/SKILL.md).
Containers on a serverless platform: [azure-container-apps-deployer](../azure-container-apps-deployer/SKILL.md).
Infrastructure as code: [azure-bicep-iac-writer](../azure-bicep-iac-writer/SKILL.md).

## Plans and SKUs

| Tier | SKUs | Use for | Notes |
|------|------|---------|-------|
| Free / Shared | F1, D1 | Experiments | No Always On, no custom TLS, no slots, CPU quotas |
| Basic | B1-B3 | Dev/test, small internal apps | Always On and custom domains yes; no slots, no autoscale |
| Standard | S1-S3 | Small production | Slots (5), autoscale; older hardware, usually worse value than Premium v3/v4 |
| Premium v3 / v4 | P0v3-P3v3, P0v4-P3v4 (plus memory-optimized variants) | Production | Faster hardware, more slots (20), zone redundancy, VNet integration; check regional availability of v4 |
| Isolated v2 | I1v2+ | App Service Environment (single-tenant, fully private) | Highest cost; compliance needs |

Apps in the same plan share its instances. Put noisy or critical apps in their own plan. `az appservice plan create --sku
P0v3 --is-linux` for Linux; Python runs only on Linux.

## Startup Command (Python)

App Service's Python image runs a custom startup command if set; otherwise it detects Django (`wsgi.py`) or Flask
(`app.py`/`application.py`) and starts Gunicorn. **With Python 3.14+ it also detects FastAPI.** On 3.13 and earlier a
FastAPI app needs a startup command:

```bash
az webapp config set -g rg -n orders-api \
  --startup-file "gunicorn -w 2 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000 --timeout 120 app.main:app"
```

Alternatives: `python -m fastapi run app/main.py --port 8000 --workers 2 --proxy-headers --forwarded-allow-ips '*'`, or
`python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2 --proxy-headers`. Rules:

- The built-in Python image expects the app on port 8000. Custom containers listen on whatever `WEBSITES_PORT` says.
- Never `--reload` in Azure: it watches files, restarts and wastes CPU.
- Workers: `(2 x vCPU) + 1` is a WSGI rule of thumb. Async FastAPI apps usually need fewer: start with one or two per vCPU
  and load test. With autoscale, Microsoft recommends deriving worker count from `NUM_CORES`.
- Plain `gunicorn app.main:app` without `-k uvicorn.workers.UvicornWorker` fails for FastAPI: Gunicorn's default worker is WSGI.

## Deployment Routes

| Route | When | Key command / action |
|-------|------|----------------------|
| `az webapp up` | First deploy from a laptop; creates RG, plan and app; zips and builds | `az webapp up -n orders-api -g rg --runtime PYTHON:3.13 --sku P0v3` |
| ZIP deploy | Scripted deploys of a built or source package | `az webapp deploy -g rg -n orders-api --src-path app.zip --type zip` |
| GitHub Actions | CI/CD from GitHub | `azure/login@v2` (OIDC) + `azure/webapps-deploy@v3` |
| Azure Pipelines | CI/CD from Azure DevOps | `AzureWebApp@1` with a workload identity federation service connection |
| Custom container | System packages, non-standard runtimes, same image as other platforms | `az webapp create --container-image-name acr.azurecr.io/api:tag` + `acrUseManagedIdentityCreds` |
| Local Git / FTP | Avoid | Need basic-auth publishing credentials; disable them instead |

For source ZIPs set `SCM_DO_BUILD_DURING_DEPLOYMENT=true` so Oryx creates the virtual environment and installs
`requirements.txt`/`pyproject.toml`. Without it you get `ModuleNotFoundError` at startup. If you build in CI and ship the
`.venv`/site-packages, keep the flag off and make sure the build OS matches (Linux, same Python minor).

## Workflow

```
1. PLAN      -> Linux plan, tier by need (slots, autoscale, VNet); one plan per critical app
2. CREATE    -> az webapp create --runtime "PYTHON:3.13" (or 3.14); system-assigned identity
3. HARDEN    -> httpsOnly, minTlsVersion 1.2+, ftpsState Disabled, basic-auth publishing off, remote debugging off
4. CONFIG    -> startup command, SCM_DO_BUILD_DURING_DEPLOYMENT, app settings with Key Vault references, slot settings
5. HEALTH    -> healthCheckPath (/health/ready), Always On, 2+ instances so Health check can replace bad ones
6. DEPLOY    -> staging slot -> warm up -> swap (references/deploy-and-slots.md)
7. OBSERVE   -> App Insights (auto-instrumentation or OpenTelemetry distro), log stream, alerts
8. VERIFY    -> scripts/appservice_config_check.py on the exported config
```

## Security Baseline

| Setting | Value | Command |
|---------|-------|---------|
| HTTPS only | true | `az webapp update -g rg -n app --https-only true` |
| Minimum TLS | 1.2 (1.3 where clients allow) | `az webapp config set -g rg -n app --min-tls-version 1.2` |
| FTP | Disabled | `az webapp config set -g rg -n app --ftps-state Disabled` |
| Basic-auth publishing (FTP and SCM) | Off | `az resource update ... --resource-type basicPublishingCredentialsPolicies --name scm --set properties.allow=false` (and `--name ftp`) |
| Remote debugging | Off | `az webapp config set -g rg -n app --remote-debugging-enabled false` |
| Secrets | Key Vault references `@Microsoft.KeyVault(SecretUri=...)` or managed identity | identity needs **Key Vault Secrets User** |
| Network | Access restrictions, private endpoint for inbound; VNet integration for outbound | `az webapp vnet-integration add`, `az webapp config access-restriction add` |

With basic auth off, deploy with Microsoft Entra identities: `az webapp deploy` after `az login`, or OIDC in CI.

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| ASD001 | high | `httpsOnly` is false |
| ASD002 | high | `minTlsVersion` below 1.2 |
| ASD003 | medium | `ftpsState` is `AllAllowed` (plain FTP) |
| ASD004 | medium | `alwaysOn` false on a Standard/Premium/Isolated plan (idle unload, slow first request) |
| ASD005 | medium | No `healthCheckPath` |
| ASD006 | high | FastAPI app with no startup command on Python 3.13 or earlier, a WSGI-only Gunicorn command, or `--reload` |
| ASD007 | medium | Code deployment without `SCM_DO_BUILD_DURING_DEPLOYMENT=true` |
| ASD008 | high | Secret-looking app setting stored as plain text instead of a Key Vault reference |
| ASD009 | high | Remote debugging enabled |
| ASD010 | medium | Python version past end of support (low when it ends within 180 days) |

## Output

The plan/SKU choice, the startup command, deployment route with exact commands or workflow YAML, slot and swap plan,
security settings, monitoring setup, and findings from the config check with fixes.

## Scripts

```bash
# Export the three parts, then check them (bash; see the script docstring for PowerShell)
az webapp show -g rg -n orders-api > site.json
az webapp config show -g rg -n orders-api > config.json
az webapp config appsettings list -g rg -n orders-api > settings.json
python scripts/appservice_config_check.py --site site.json --config config.json --settings settings.json --sku P0v3

# Or one combined file {"site": ..., "config": ..., "appSettings": [...], "sku": "P0v3"}
python scripts/appservice_config_check.py combined.json --framework fastapi --json
```

`scripts/appservice_config_check.py` checks the live configuration against the baseline above (standard library only).
`--framework` is `fastapi` (default), `flask`, `django` or `other`; `--container` marks a custom-container app (skips the
Oryx and Python-version checks). Exit 0 clean, 1 high/medium findings, 2 unreadable input.

## Additional Resources

| File | Content |
|------|---------|
| [deploy-and-slots.md](references/deploy-and-slots.md) | CLI provisioning, ZIP deploy, GitHub Actions and Azure Pipelines with OIDC, containers from ACR, slots, swaps and slot settings |
| [operations-and-troubleshooting.md](references/operations-and-troubleshooting.md) | Scaling and autoscale, Health check, logging and App Insights, Key Vault references, VNet, custom domains, troubleshooting table |
