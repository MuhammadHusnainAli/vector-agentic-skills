---
name: azure-container-apps-deployer
description: "Deploy containerized APIs such as FastAPI services and remote MCP servers to Azure Container Apps the way they hold up in production: environments and workload profiles (Consumption, Dedicated, Flexible), Azure Container Registry pulls with managed identity instead of the admin user, the five deployment routes (az containerapp up, az containerapp create/update, YAML with --yaml, Bicep, azd), ingress (external or internal, target port, transport, session affinity for stateful MCP), revisions (single, multiple, labels, traffic splitting, blue-green), scale rules (HTTP concurrency, KEDA queues, min replicas 0 or 1), secrets with Key Vault references, health probes, jobs, VNet, custom domains, logs, and CI/CD with azure/container-apps-deploy-action or AzureContainerApps@1 over OIDC. Lints Container App YAML for missing probes, plain-text secrets, admin registry credentials, :latest tags and port mismatches. Use when deploying, scaling, securing or debugging an app on Azure Container Apps."
metadata:
  category: cloud
  subcategory: azure
  version: "1.0.0"
---

# Azure Container Apps Deployer

Azure Container Apps runs containers on a managed Kubernetes platform without exposing Kubernetes. You give it an image,
a port and scale rules, and it handles ingress, TLS, revisions and autoscaling (KEDA). Most production incidents on it come
from a short list: an app that scales to zero and makes the first user wait for a cold image pull, a registry pulled with
the admin password, secrets pasted as plain environment variables, no readiness probe so traffic hits a container that is
still loading a model, or a stateful MCP server spread across replicas without session affinity. This skill deploys an app
with those handled and picks the deployment route that fits the team.

## Trigger Conditions

Activate this skill when the user:
- Deploys a container, a FastAPI app or an MCP server to Azure Container Apps
- Chooses between `az containerapp up`, `create`, YAML, Bicep or azd, or sets up CI/CD for Container Apps
- Configures ingress, revisions, traffic splitting, scale rules, probes, secrets, identity or custom domains
- Debugs a Container App that won't start, returns 404/502, restarts in a loop or scales wrongly
- Shares a Container App YAML file for review

Pick the service first with [azure-cloud-master](../azure-cloud-master/SKILL.md). Bicep for the whole stack:
[azure-bicep-iac-writer](../azure-bicep-iac-writer/SKILL.md). Identities and roles:
[azure-identity-rbac-designer](../azure-identity-rbac-designer/SKILL.md). Logs and KQL:
[azure-monitor-observability](../azure-monitor-observability/SKILL.md).

## Concepts

| Concept | What it is | Decision |
|---------|-----------|----------|
| Environment | Security and network boundary; apps in it share a VNet and Log Analytics workspace | One per stage (dev/test/prod); VNet-integrated environment for private backends |
| Workload profile | Compute type in the environment: Consumption (serverless, scale to zero, 0.25-4 vCPU per replica), Dedicated (reserved nodes, larger sizes, GPU), Flexible (preview) | Consumption by default; Dedicated for steady load, large memory or predictable cost |
| Container app | Long-running service with optional ingress | APIs, MCP servers, workers that listen to queues |
| Job | Runs to completion: manual, scheduled (cron) or event-driven (KEDA) | Batch, migrations, nightly reports, queue drains |
| Revision | Immutable snapshot of the template (image, env, scale). A change to `properties.template` creates one | Single mode for most apps; multiple or labels for blue-green and canaries |
| Replica | One running instance of a revision | Scale rules decide the count between `minReplicas` and `maxReplicas` |

Changes under `properties.configuration` (ingress, secrets, registries) do not create a revision; changes under
`properties.template` (containers, scale, volumes) do.

## Deployment Routes

| Route | Use it when | Command shape |
|-------|-------------|---------------|
| `az containerapp up` | First deploy, demos, a developer's own environment. Creates the resource group, environment, registry and app if missing; builds from `--source` or a GitHub `--repo` | `az containerapp up --name api --resource-group rg --location westeurope --environment env --source . --ingress external --target-port 8000` |
| `az containerapp create` / `update` | Scripted deploys where infra already exists | `az containerapp update --name api --resource-group rg --image myacr.azurecr.io/api:1.4.2` |
| YAML (`--yaml`) | Full template in source control without IaC; reviewable diffs | `az containerapp create -n api -g rg --environment env --yaml app.yaml` |
| Bicep | Production: environment, registry, identity, roles and app in one reviewed template | `az deployment group create -g rg -f main.bicep -p main.bicepparam` |
| azd | Template-driven projects (infra/ + azure.yaml) where developers run one command | `azd up`, then `azd deploy` for code-only changes |

Build images in CI or with `az acr build`, tag them immutably (git SHA or semver), never `:latest` in production. The
revision then records exactly what ran.

## Workflow

```
1. ENVIRONMENT -> az containerapp env create (workload profiles enabled; --infrastructure-subnet-resource-id for VNet)
2. REGISTRY    -> ACR with admin user disabled; user-assigned identity with AcrPull on the registry
3. IDENTITY    -> same identity (or a second one) gets data-plane roles on Key Vault, Storage, Service Bus ...
4. APP         -> image by digest/tag, --registry-identity, ingress + target port, CPU/memory, env + secretref
5. PROBES      -> startup (slow model loads), readiness (dependencies), liveness (deadlock only, cheap endpoint)
6. SCALE       -> min/max replicas, HTTP concurrency rule or KEDA rule for workers
7. RELEASE     -> single revision mode, or multiple/labels with traffic split for blue-green
8. CI/CD       -> GitHub Actions or Azure Pipelines with OIDC (references/cicd-and-operations.md)
9. VERIFY      -> scripts/containerapp_yaml_lint.py on the exported YAML; az containerapp logs show; revision health
```

Export a deployed app for review with `az containerapp show -n api -g rg -o yaml > app.yaml`.

## Ingress, Ports and Probes

- `targetPort` must equal the port the process listens on. `fastapi run` listens on 8000 by default; Uvicorn on 8000;
  Gunicorn on 8000 unless `--bind` says otherwise. A mismatch shows as the app never becoming ready.
- `external: true` publishes on the internet (or the VNet edge for internal environments); `external: false` keeps the app
  reachable only inside the environment, which is right for backends called by another app.
- `transport: auto` handles HTTP/1.1 and HTTP/2; use `http2` for gRPC, `tcp` only for non-HTTP protocols.
- `allowInsecure: false` (the default): plain HTTP is redirected to HTTPS. Leave it off.
- Probes: if ingress is enabled and you define none, the platform adds TCP probes on the target port. TCP only proves the
  socket is open. Define HTTP probes: `startup` with a generous `failureThreshold` for apps that load models, `readiness`
  on an endpoint that checks critical dependencies, `liveness` on a cheap endpoint that never calls dependencies (a
  failing database must not restart every replica). Endpoint design:
  [health-check-endpoint-designer](../../../programming/backend-apis/health-check-endpoint-designer/SKILL.md).

## Scaling

| Setting | Guidance |
|---------|----------|
| `minReplicas: 0` | Free when idle; the first request waits for a replica to start (image pull + app start, often 5-30 s). Fine for internal tools and queue workers |
| `minReplicas: 1`+ | User-facing APIs and MCP servers; two or more for zone resilience |
| `maxReplicas` | Always set it; it caps cost and protects the database (pool size x replicas <= DB connections) |
| HTTP rule | `concurrentRequests` per replica (default 10). Set from load tests: roughly the requests one replica handles at target latency |
| KEDA rules | `azure-servicebus`, `azure-queue`, `azure-eventhub`, `cron` ...; authenticate with managed identity (`identity` on the rule) rather than connection-string secrets where the scaler supports it |

Workers versus replicas for Python: run one or two Uvicorn workers per replica and let Container Apps add replicas. A
replica with 0.5 vCPU gains nothing from four workers.

## Secrets and Identity

- Secrets live in `configuration.secrets`; containers reference them with `secretRef`. Never put a secret in `env.value`.
- Prefer Key Vault references: `{"name": "db-password", "keyVaultUrl": "https://kv.vault.azure.net/secrets/db-password", "identity": "<identity resource ID or system>"}`.
  The identity needs **Key Vault Secrets User**. On the CLI: `--secrets "db-password=keyvaultref:<SECRET_URI>,identityref:<USER_ASSIGNED_ID>"`
  (system-assigned identity can't be used at create time because it doesn't exist yet).
- Better still, use no secret: the app's managed identity with `DefaultAzureCredential` talks to Storage, Service Bus,
  Key Vault, Azure SQL and PostgreSQL directly.
- Registry: `registries: [{server: myacr.azurecr.io, identity: <USER_ASSIGNED_ID>}]` with AcrPull. Disable the ACR admin
  user (`az acr update -n myacr --admin-enabled false`).

## FastAPI and MCP Servers on Container Apps

- Start command: `fastapi run --port 8000 --proxy-headers --forwarded-allow-ips "*"` (or the Dockerfile `CMD ["fastapi",
  "run", "--proxy-headers"]`). TLS ends at the Container Apps edge; proxy headers keep generated URLs and redirects on `https`.
- `app.mcp()` (FastAPI 0.169+) checks the `Host` header. Set `FASTAPI_PUBLIC_URL=https://<app>.<env-domain>.<region>.azurecontainerapps.io`
  (or the custom domain), or clients get `421 Misdirected Request`. The official MCP SDK needs the same hostname in
  `TransportSecuritySettings(allowed_hosts=[...])`. Details: [fastapi-mcp-server-builder](../../../programming/fastapi/fastapi-mcp-server-builder/SKILL.md).
- Stateless Streamable HTTP (what `app.mcp()` uses, and every 2026-07-28 protocol client) needs no affinity. A stateful
  server for older clients needs `ingress.stickySessions.affinity: sticky`, which only works in single revision mode with
  HTTP ingress.
- More on containers, workers and OpenTelemetry: [fastapi-deployment-observability](../../../programming/fastapi/fastapi-deployment-observability/SKILL.md).

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| ACA001 | high | No health probes on an app with ingress (platform TCP defaults only) |
| ACA002 | medium | `minReplicas: 0` (or unset) on an app with external ingress: cold start on the first request |
| ACA003 | high | Secret-looking environment variable set with `value` instead of `secretRef` |
| ACA004 | high | Registry authenticated with a password secret or admin credentials instead of a managed identity |
| ACA005 | medium | Image tag `:latest` or no tag |
| ACA006 | medium | Container without explicit `resources` (cpu/memory) |
| ACA007 | high | `targetPort` differs from the port the app listens on (`--expect-port`) |
| ACA008 | high | `allowInsecure: true` on ingress |
| ACA009 | medium | `maxReplicas: 1` (no redundancy, cannot scale); low when unset (implicit platform default instead of a deliberate cap) |
| ACA010 | low | Multiple revision mode without an ingress `traffic` section |

## Output

The chosen route with exact commands (or YAML/Bicep), ingress, probe, scale and secret settings, the identity and role
assignments, the CI/CD workflow, and lint findings for the reviewed YAML.

## Scripts

```bash
python scripts/containerapp_yaml_lint.py app.yaml                    # lint an exported or hand-written Container App YAML
python scripts/containerapp_yaml_lint.py app.yaml --expect-port 8000 # also check targetPort
python scripts/containerapp_yaml_lint.py app.yaml --json             # machine-readable findings
```

`scripts/containerapp_yaml_lint.py` reads the YAML produced by `az containerapp show -o yaml` or written for `--yaml`
(standard library only, indentation-based parsing). Exit 0 clean, 1 high/medium findings, 2 unreadable input.

## Additional Resources

| File | Content |
|------|---------|
| [deploy-commands.md](references/deploy-commands.md) | End-to-end CLI: environment, ACR with identity pull, create/update, YAML template, Key Vault secrets, probes, scale rules, jobs, domains |
| [cicd-and-operations.md](references/cicd-and-operations.md) | GitHub Actions and Azure Pipelines with OIDC, revisions and blue-green, logs, troubleshooting table |
