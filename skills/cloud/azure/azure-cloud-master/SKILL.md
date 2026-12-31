---
name: azure-cloud-master
description: "Master entry point for any Microsoft Azure task: picks the right way to work (portal, az CLI, Azure PowerShell, azd, Bicep/ARM, Terraform, SDKs with DefaultAzureCredential, REST, VS Code, Cloud Shell, GitHub Actions or Azure Pipelines), the right compute (Functions Flex Consumption, Premium, Dedicated, Container Apps, App Service, AKS, VMs, Static Web Apps), data store (Azure SQL, PostgreSQL Flexible Server, Cosmos DB, Storage, Redis) and messaging service (Service Bus, Event Grid, Event Hubs, Storage Queues), and applies the baseline every workload needs: resource hierarchy, naming and tagging, managed identity and RBAC, Key Vault, private networking, monitoring, cost control, Well-Architected and landing-zone guidance. Routes to the specialised Azure, FastAPI and backend skills and ships a service picker script. Use when starting an Azure project, choosing an Azure service or tool, reviewing an Azure architecture, or when the request mentions Azure without naming a specific service."
metadata:
  category: cloud
  subcategory: azure
  version: "1.0.0"
---

# Azure Cloud Master

Most Azure problems are decided before the first resource exists: which compute service, which tool provisions it, which
identity calls what, and where the logs go. Get those wrong and you end up with connection strings in app settings, a
Function App on a plan that cannot reach a private database, or a portal-built environment nobody can recreate. This skill
is the front door for Azure work. It settles those choices with explicit rules, applies a security and operations
baseline, and hands off to the specialised skill for the job.

## Trigger Conditions

Activate this skill when the user:
- Starts a new Azure workload or asks "how should I host / deploy / build this on Azure?"
- Has to choose between Azure services (Functions vs Container Apps vs App Service vs AKS, Service Bus vs Event Grid, Cosmos DB vs PostgreSQL)
- Asks which tool to use: portal, az CLI, PowerShell, azd, Bicep, Terraform, SDK, REST
- Wants an Azure architecture, landing zone, naming convention, tagging policy or security baseline reviewed
- Mentions Azure without naming a specific service; route to the right sibling skill once the need is clear

## Routing Table

| Need | Open this skill |
|------|-----------------|
| Install and use `az`, `azd`, `func`, Azure PowerShell; login methods; scripting on bash vs PowerShell | [azure-cli-tooling-guide](../azure-cli-tooling-guide/SKILL.md) |
| Build a Function App locally (Python v2 model, triggers, host.json, FastAPI on Functions) | [azure-functions-app-developer](../azure-functions-app-developer/SKILL.md) |
| Provision and deploy a Function App from the command line (az, func, azd, PowerShell, slots) | [azure-functions-cli-deployment](../azure-functions-cli-deployment/SKILL.md) |
| CI/CD for Function Apps (GitHub Actions with OIDC, Azure Pipelines) | [azure-functions-cicd-pipeline](../azure-functions-cicd-pipeline/SKILL.md) |
| Containers (FastAPI, workers, jobs) on Azure Container Apps | [azure-container-apps-deployer](../azure-container-apps-deployer/SKILL.md) |
| Web apps and APIs on App Service | [azure-app-service-deployer](../azure-app-service-deployer/SKILL.md) |
| Infrastructure as code with Bicep (and when Terraform fits) | [azure-bicep-iac-writer](../azure-bicep-iac-writer/SKILL.md) |
| Managed identity, Entra ID, RBAC roles, Key Vault | [azure-identity-rbac-designer](../azure-identity-rbac-designer/SKILL.md) |
| Application Insights, Log Analytics, KQL, alerts | [azure-monitor-observability](../azure-monitor-observability/SKILL.md) |
| Trigger delivery semantics (Service Bus, Event Hubs, Event Grid, Cosmos change feed) | [azure-functions-trigger-writer](../../../programming/backend-apis/azure-functions-trigger-writer/SKILL.md) |
| Cold starts on serverless | [serverless-cold-start-optimizer](../../../programming/backend-apis/serverless-cold-start-optimizer/SKILL.md) |
| FastAPI service shipped to containers / Azure | [fastapi-deployment-observability](../../../programming/fastapi/fastapi-deployment-observability/SKILL.md) |
| MCP server in FastAPI (with Entra ID auth) | [fastapi-mcp-server-builder](../../../programming/fastapi/fastapi-mcp-server-builder/SKILL.md) |

## Ways to Work with Azure

Every option below drives the same Azure Resource Manager (ARM) API. Pick by repeatability, not habit.

| Tool | Use it for | Avoid it for |
|------|-----------|--------------|
| Azure portal | Exploring, one-off diagnosis, "Diagnose and solve problems", reading metrics | Anything you must recreate; production changes without a record |
| Azure CLI (`az`) | Scripts, CI steps, quick provisioning, querying with `--query` | Large environments as long imperative scripts (drift, ordering) |
| Azure PowerShell (`Az` module) | Windows/PowerShell shops, object pipelines, automation runbooks | Mixing with az in one script |
| Azure Developer CLI (`azd`) | App + infra as one unit from a template (`azd init -t`, `azd up`), dev environments, `azd pipeline config` | Fine-grained ops on shared platform resources |
| Bicep (compiles to ARM JSON) | Declarative infra for anything long-lived; `what-if` previews; Azure Verified Modules | Multi-cloud estates |
| Terraform (`azurerm`, `azapi`) | Multi-cloud teams, existing Terraform platform; `azapi` for day-zero API versions | Teams with no state-management discipline |
| SDKs (`azure-identity` + service SDKs) | Application code talking to Storage, Service Bus, Key Vault, Cosmos DB | Provisioning infrastructure from the app |
| REST / `az rest` | APIs not yet in CLI/SDK, preview features | Routine work the CLI covers |
| VS Code Azure extensions | Local Functions dev, quick deploys of dev apps, browsing resources | Production deployments (no review trail) |
| Cloud Shell | Zero-install az/PowerShell/azd/Terraform in the browser | Long-running or private-network work |
| GitHub Actions / Azure Pipelines | Every production deployment, with OIDC / workload identity federation | Storing long-lived secrets |

Rule: production resources come from code (Bicep/Terraform/azd) through a pipeline. The CLI and portal are for
bootstrap, investigation and break-glass, and anything done by hand gets back-ported to code.

## Resource Hierarchy, Naming and Tagging

```
Tenant (Entra ID) -> Management groups -> Subscriptions -> Resource groups -> Resources
```

- Subscriptions are the billing, quota and blast-radius boundary: separate prod from non-prod at subscription level.
- Resource groups hold resources that share a lifecycle (deployed and deleted together). One app + environment per group is a good default.
- Policies and RBAC assigned at a management group inherit downward; assign at the highest scope that is still correct.
- Pick regions by data residency, latency to users, service availability (Flex Consumption is not in every region) and availability zones. Use paired/secondary regions for DR.

Naming follows the Cloud Adoption Framework pattern `<type>-<workload>-<env>-<region>-<instance>`:

| Resource | Abbreviation | Example | Constraint |
|----------|--------------|---------|------------|
| Resource group | `rg` | `rg-orders-prod-weu` | 1-90 chars |
| Function App | `func` | `func-orders-prod-weu-001` | 2-60 chars, globally unique host name |
| App Service / web app | `app` | `app-orders-prod-weu` | globally unique |
| Container App / environment | `ca` / `cae` | `ca-orders-api-prod` | 2-32 chars, lowercase |
| Storage account | `st` | `stordersprodweu001` | 3-24 lowercase letters and digits, no hyphens, globally unique |
| Key Vault | `kv` | `kv-orders-prod-weu` | 3-24 chars, globally unique |
| Log Analytics / App Insights | `log` / `appi` | `log-orders-prod-weu` | |
| User-assigned identity | `id` | `id-orders-prod` | |
| Container registry | `cr` | `crordersprod` | 5-50 alphanumerics, globally unique |

Tag every resource group and resource with at least `env`, `owner`, `costCenter`, `app`, and enforce with Azure Policy
(`Require a tag on resources`, `Inherit a tag from the resource group`).

## Choosing Compute

Work down the list; take the first that fits. `scripts/azure_service_picker.py` applies the same rules.

| Option | Pick when | Watch out for |
|--------|-----------|---------------|
| Functions, Flex Consumption | Event-driven or bursty HTTP, scale to zero, per-execution billing, VNet needed | Linux only, one app per plan, no slots (rolling updates in preview), 230 s HTTP response limit, regional core quota |
| Functions, Premium (Elastic Premium) | Functions with always-warm instances, slots, Windows, long runs | Minimum one instance always billed |
| Functions, Dedicated (App Service plan) | Spare App Service capacity, predictable load | No event-driven scale |
| Functions on Container Apps | Functions programming model plus custom container and Container Apps features | Fewer Functions features than Flex/Premium |
| Container Apps | HTTP APIs (FastAPI), workers, background jobs, Dapr, KEDA scaling incl. scale to zero, GPUs (serverless GPU) | You own the image, patch base images |
| App Service | Classic web apps and APIs, code or container, slots, easy auth, steady traffic | No scale to zero |
| AKS | Many services, platform team, Kubernetes ecosystem needs, fine control of networking | Operational cost; you run Kubernetes |
| Virtual machines / VMSS | Lift-and-shift, OS-level control, licensed software | Patching, scaling are yours |
| Static Web Apps | SPA/static front end with optional managed Functions API | Not for heavy back ends |

Linux Consumption is legacy for Python: 3.12 is its last Python version and Microsoft directs new and existing apps to
Flex Consumption. In-place migration to Flex is not supported; create a new app.

## Choosing Data and Messaging

| Need | Choose | Notes |
|------|--------|-------|
| Relational, SQL Server compatible | Azure SQL Database (serverless or provisioned) | Entra-only auth, private endpoint |
| Relational, open source | Azure Database for PostgreSQL Flexible Server | Entra auth, PgBouncer built in, zone-redundant HA |
| Global, multi-model, low-latency key access | Cosmos DB (NoSQL API) | Partition key design is everything; RU budgeting |
| Blobs, files, simple queues/tables | Storage account | Disable shared key where possible, use RBAC |
| Cache, sessions, rate limits | Azure Managed Redis | Entra auth, private endpoint |
| Commands/work items with ordering, sessions, DLQ, transactions | Service Bus | Premium for VNet/large messages |
| Reacting to resource or app events (fan-out, push) | Event Grid | Dead-letter destination, retries up to 24 h |
| High-volume telemetry/event streams, replay | Event Hubs (Kafka-compatible) | Partitions, checkpointing |
| Cheap simple queue next to Functions | Storage Queues | 64 KB messages, no ordering |

## Baseline for Every Workload

1. **Identity first.** Managed identity for every app; RBAC data-plane roles instead of keys; `DefaultAzureCredential` in code; OIDC federation for CI. No connection strings with account keys. See [azure-identity-rbac-designer](../azure-identity-rbac-designer/SKILL.md).
2. **Secrets in Key Vault** with RBAC authorization, purge protection on; reference them from app settings with `@Microsoft.KeyVault(SecretUri=...)`.
3. **Network.** Public endpoints only where needed; private endpoints for data services; VNet integration for outbound from Functions/App Service/Container Apps; NSGs; disable public network access on storage/Key Vault when private.
4. **TLS and HTTPS only**, minimum TLS 1.2, FTP/basic publishing credentials disabled.
5. **Observability.** One Log Analytics workspace per environment, workspace-based Application Insights, diagnostic settings on every resource, alerts on failures and saturation. See [azure-monitor-observability](../azure-monitor-observability/SKILL.md).
6. **Infrastructure as code** with `what-if` in PR and deployment through pipelines. See [azure-bicep-iac-writer](../azure-bicep-iac-writer/SKILL.md).
7. **Cost.** Budgets with alerts per subscription/resource group, tags for showback, autoscale limits (max instance counts), reservations/savings plans for steady compute, delete idle non-prod.
8. **Resilience.** Zone redundancy where offered, backups/PITR verified, documented RTO/RPO, health probes.
9. **Governance.** Azure Policy initiatives (allowed regions, required tags, deny public IP on NICs), Defender for Cloud recommendations reviewed.

## Workflow

```
1. CLARIFY  -> workload shape (HTTP API, events, jobs, web), runtime, latency/throughput, run duration,
               private networking, compliance/residency, team skills, budget
2. PICK     -> compute, data, messaging with the tables above (scripts/azure_service_picker.py)
3. TOOLING  -> IaC choice (Bicep or Terraform), CLI for bootstrap, pipeline (GitHub Actions or Azure Pipelines)
4. BASELINE -> hierarchy, names, tags, identity, Key Vault, network, monitoring, budgets (checklist above)
5. ROUTE    -> open the specialised skill from the routing table for build/deploy details
6. REVIEW   -> run the review codes below against the design or existing environment
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| AZM001 | high | Secrets or account keys in app settings, code or pipeline variables instead of managed identity / Key Vault |
| AZM002 | high | Production resources created by hand with no IaC source of truth |
| AZM003 | high | Data services reachable from the public internet without need (no private endpoint / firewall) |
| AZM004 | high | Owner/Contributor granted to apps or CI identities where a data-plane or scoped role suffices |
| AZM005 | medium | New Python Function App on Linux Consumption or Windows (use Flex Consumption on Linux) |
| AZM006 | medium | Prod and non-prod sharing a subscription or resource group |
| AZM007 | medium | No diagnostic settings / Application Insights, or no alerts |
| AZM008 | medium | No budgets or cost alerts; autoscale without maximum |
| AZM009 | low | Names or tags not following a convention; missing `owner` / `env` tags |
| AZM010 | low | Compute choice mismatched to workload (e.g. AKS for a single API, VMs for an event handler) |

## Output

A short decision record: chosen services and tools with one-line reasons, rejected alternatives, the baseline checklist
with gaps marked, names and tags, review findings by code, and which skill to open next.

## Scripts

`scripts/azure_service_picker.py` ranks Azure compute options for a workload from flags or a JSON spec, prints the
reasons for and against each option, and names the skill to open next.

```bash
python scripts/azure_service_picker.py --workload api --runtime python --scale-to-zero --needs-vnet
python scripts/azure_service_picker.py --workload job --max-duration-min 90 --gpu
python scripts/azure_service_picker.py --spec workload.json --json
```

Exit code 0 when a recommendation is produced, 2 on invalid input.

## Additional Resources

| File | Content |
|------|---------|
| [tools-and-ways-of-working.md](references/tools-and-ways-of-working.md) | Each way to work with Azure in detail: install, auth, typical commands, when to use |
| [service-selection.md](references/service-selection.md) | Compute, data, messaging and networking decision guides with limits |
| [baseline-and-governance.md](references/baseline-and-governance.md) | Landing zones, Well-Architected pillars, security baseline, cost management, policy starter set |
