# App Service: operations and troubleshooting

## Scaling

| Lever | How | Notes |
|-------|-----|-------|
| Scale up | `az appservice plan update -g rg -n plan --sku P1v3` | More CPU/memory per instance; short restart |
| Scale out (manual) | `az appservice plan update -g rg -n plan --number-of-workers 3` | All apps in the plan run on every instance |
| Autoscale (rules) | `az monitor autoscale create --resource <plan id> --min-count 2 --max-count 10 --count 2` plus `az monitor autoscale rule create ... --condition "CpuPercentage > 70 avg 10m" --scale out 1` | Standard tier and up; add a matching scale-in rule |
| Automatic scaling | Premium v2/v3/v4: platform scales on HTTP traffic with prewarmed instances | Set a maximum burst; simpler than rules for web traffic |
| Workers per instance | Gunicorn `-w` in the startup command | Tie to cores; too many workers exhaust memory and DB connections |

Database connections: `instances x workers x pool size` must stay below the database limit
([database-connection-pool-tuner](../../../../programming/backend-apis/database-connection-pool-tuner/SKILL.md)).

## Health check

- Set `healthCheckPath` to an endpoint that returns 200 only when the instance can serve traffic (readiness). App Service
  pings it on every instance once a minute; after repeated failures (`WEBSITE_HEALTHCHECK_MAXPINGFAILURES`, 2-10) the
  instance leaves the load balancer, and persistently unhealthy instances are replaced (at most one per hour, three per
  day per plan).
- It only helps with 2+ instances. With one instance there is nothing to route to.
- Don't make it call slow dependencies on every ping; cache the dependency state for a few seconds.
- Design: [health-check-endpoint-designer](../../../../programming/backend-apis/health-check-endpoint-designer/SKILL.md).

## Logging and monitoring

```bash
az webapp log config -g rg -n orders-api --docker-container-logging filesystem   # capture stdout/stderr
az webapp log tail -g rg -n orders-api                                           # live log stream
az webapp log download -g rg -n orders-api --log-file logs.zip
```

- Send logs to Log Analytics with a diagnostic setting (`AppServiceConsoleLogs`, `AppServiceHTTPLogs`,
  `AppServicePlatformLogs`); filesystem logging turns itself off after 12 hours.
- Application Insights for Python: either enable auto-instrumentation in the portal (no code change) or add the Azure
  Monitor OpenTelemetry distro (`configure_azure_monitor()`) in code. Use one, not both, or telemetry duplicates. FastAPI
  0.142+ also has native OpenTelemetry; pick one instrumentation path
  ([azure-monitor-observability](../../azure-monitor-observability/SKILL.md)).
- Alerts worth having: HTTP 5xx rate, response time P95, Health check status, CPU and memory percentage on the plan.

## App settings and Key Vault references

- App settings become environment variables. Values are encrypted at rest but visible to anyone with read access to
  the app's configuration; secrets belong in Key Vault.
- Reference syntax: `@Microsoft.KeyVault(SecretUri=https://<vault>.vault.azure.net/secrets/<name>)` (latest version,
  refreshed within 24 hours or on restart) or `@Microsoft.KeyVault(VaultName=<vault>;SecretName=<name>)`. Pin a version
  in the URI only if you want rotation to require a config change.
- The app identity needs **Key Vault Secrets User** on the vault (RBAC mode). With a vault firewall, use VNet integration
  and set `vnetRouteAllEnabled`/the `keyVaultReferenceIdentity` as needed. The portal shows a green check per reference
  when it resolves.
- Better than any secret: managed identity directly to the service (Azure SQL, PostgreSQL, Storage, Service Bus).

## Networking

| Need | Feature |
|------|---------|
| Restrict who can call the app | Access restrictions (IP/service tags/VNet rules); also on the SCM site |
| Private inbound only | Private endpoint + disable public network access |
| Reach private resources (DB, Key Vault behind firewall) | Regional VNet integration (`az webapp vnet-integration add -g rg -n app --vnet vnet --subnet snet-apps`) |
| Front door / WAF | Azure Front Door or Application Gateway in front; lock the app to the Front Door service tag + `X-Azure-FDID` header |

## Custom domains and TLS

```bash
az webapp config hostname add -g rg --webapp-name orders-api --hostname api.example.com      # after CNAME + asuid TXT record
az webapp config ssl create -g rg -n orders-api --hostname api.example.com                    # free managed certificate
az webapp config ssl bind -g rg -n orders-api --certificate-thumbprint <thumbprint> --ssl-type SNI
```

Managed certificates renew automatically; they don't cover wildcards (bring a Key Vault certificate for those).

## FastAPI behind App Service

- TLS ends at the App Service front end; requests arrive over HTTP with `X-Forwarded-Proto`. Start Uvicorn/FastAPI with
  `--proxy-headers --forwarded-allow-ips '*'` (or Gunicorn with `--forwarded-allow-ips '*'`) so `request.url` and
  redirects use `https`.
- `WEBSITE_HOSTNAME` holds the default host name; use it (or the custom domain) for `FASTAPI_PUBLIC_URL` when the app
  serves an MCP endpoint with `app.mcp()`. See [fastapi-mcp-server-builder](../../../../programming/fastapi/fastapi-mcp-server-builder/SKILL.md).
- App Service's front end times out requests after 230 seconds. Long work goes to a queue or a background worker.
- WebSockets: enable with `az webapp config set --web-sockets-enabled true`; SSE works but keep-alive comments every
  15-30 s stop idle proxies from closing the stream.

## Troubleshooting

| Symptom | Usual cause | Fix |
|---------|-------------|-----|
| "Application Error" / container exits | Startup command wrong, module path wrong, app crashes on import | `az webapp log tail`; run the startup command locally in the same Python version |
| `ModuleNotFoundError` | Dependencies not installed: build flag off, requirements file not at root, Windows venv shipped | `SCM_DO_BUILD_DURING_DEPLOYMENT=true`, redeploy source |
| `TypeError: ... takes 1 positional argument but 2 were given` / app hangs | FastAPI served by Gunicorn sync worker | Add `-k uvicorn.workers.UvicornWorker` |
| Default "Hey, Python developers!" page | No app detected and no startup command (Python 3.13 or earlier with FastAPI) | Set the startup command |
| 502/503 after deploy, then fine | Cold start; Always On off; warm-up path missing | Always On; `WEBSITE_WARMUP_PATH`; deploy via slot swap |
| Container didn't respond to HTTP pings on port | App listens on wrong port or 127.0.0.1 | Bind `0.0.0.0:8000` (built-in image) or set `WEBSITES_PORT` (custom container) |
| Key Vault reference shows red | Missing role, firewall, wrong URI | Grant Key Vault Secrets User; VNet integration; check the reference status in the portal |
| 401 on deploy after disabling basic auth | Using a publish profile | Switch to OIDC/Entra login |
