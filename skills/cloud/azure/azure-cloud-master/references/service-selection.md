# Service Selection Guides

Facts current as of December 2026. Limits change; confirm quotas and regional availability in the current docs before
committing to a design.

## Compute decision flow

```
Is it a static site or SPA?                          -> Static Web Apps (+ managed or linked API)
Is it triggered by events / bursty HTTP, short runs? -> Azure Functions
    need VNet, scale to zero, Linux                  -> Flex Consumption (default)
    need slots, Windows, always-warm, very long runs -> Premium (EP1-EP3)
    already paying for an App Service plan           -> Dedicated
    need a custom container + Functions model        -> Functions on Container Apps (or Flex container image, preview)
Is it a container (API, worker, job), any language? -> Container Apps (Consumption or Dedicated workload profiles)
Is it a classic web app wanting slots + easy auth?   -> App Service (Linux, P0v4+ for prod)
Many services, platform team, k8s ecosystem needed? -> AKS (Automatic for less ops)
Needs OS control / licensed software / lift-shift?  -> VMs or VM Scale Sets
```

## Azure Functions hosting plans

| | Flex Consumption | Premium | Dedicated | Container Apps | Consumption (legacy) |
|--|--|--|--|--|--|
| OS | Linux | Windows/Linux | Windows/Linux | Linux container | Windows/Linux |
| Scale to zero | Yes | No (min 1) | No | Yes (min replicas 0) | Yes |
| Max scale-out | 1000 per function group | 100 (Windows) / 20-100 (Linux) | 10-30 | Configurable | 200 |
| VNet integration | Yes | Yes | Yes | Yes | No |
| Default / max timeout (min) | 30 / unbounded | 30 / unbounded | 30 / unbounded | 30 / unbounded | 5 / 10 |
| Deployment slots | No (rolling updates, preview) | Yes | Yes | Revisions | Windows only |
| Instance memory | 512, 2048 (default), 4096 MB | 3.5-14 GB | plan SKU | Profile | 1.5 GB |
| Billing | Executions + always-ready | Instances | Plan | vCPU/memory-seconds | Executions |

HTTP-triggered functions must respond within 230 seconds on every plan (load balancer idle timeout); use Durable Functions
or a queue for longer work. Flex host startup must finish in 30 seconds. Flex apps in one subscription and region share a
default 250-core quota (512 MB = 0.25 core, 2048 MB = 1 core, 4096 MB = 2 cores per instance); always-ready instances count.

Python support (Functions): 3.11, 3.12, 3.13, 3.14 GA; 3.15 preview. Python apps run on Linux only. 3.12 is the last
version for Linux Consumption.

## Container Apps vs App Service vs AKS for a FastAPI API

| Concern | Container Apps | App Service | AKS |
|---------|----------------|-------------|-----|
| Scale to zero | Yes (HTTP/KEDA rules) | No | With KEDA + virtual nodes, complex |
| Deploy unit | Container image, revisions with traffic split | Code (Oryx build) or container, slots | Manifests/Helm |
| Background workers / cron | Container Apps jobs (manual, schedule, event) | WebJobs (limited) | CronJobs |
| Built-in auth | Easy Auth | Easy Auth | Bring your own |
| Ops burden | Low | Low | High |
| When | Default for containerised APIs and workers | Teams wanting code deploy + slots | Many services, mesh, custom operators |

## Data stores

| Store | Strengths | Pick when | Not when |
|-------|-----------|-----------|----------|
| Azure SQL Database | T-SQL, serverless auto-pause, Hyperscale | SQL Server skills/apps | Postgres ecosystem needed |
| PostgreSQL Flexible Server | Postgres extensions (pgvector), built-in PgBouncer, zone HA | Open-source relational, Python/SQLAlchemy apps | Global multi-region writes |
| Cosmos DB (NoSQL) | Single-digit ms reads, global distribution, autoscale RU | Key-value/document access by partition key | Ad-hoc relational joins |
| Storage (Blob/Table/Queue/Files) | Cheap, massive | Files, artifacts, simple tables/queues | Transactions across items |
| Azure Managed Redis | Sub-ms cache | Cache-aside, sessions, rate limiting | System of record |
| Azure AI Search | Full-text + vector search | Search/RAG retrieval | Primary store |

## Messaging

| Service | Model | Ordering | Retention | Pick when |
|---------|-------|----------|-----------|-----------|
| Service Bus | Queues/topics, peek-lock | Sessions | Until consumed (TTL) | Business commands, workflows, DLQ, transactions |
| Event Grid | Push pub/sub of discrete events | No | 24 h retry | React to Azure resource events or app events, webhooks |
| Event Hubs | Partitioned log, Kafka API | Per partition | 1-90 days | Telemetry, streaming, replay |
| Storage Queues | Simple queue | No | 7 days default | Cheap decoupling next to Functions |

Delivery semantics and handler code per trigger:
[azure-functions-trigger-writer](../../../../programming/backend-apis/azure-functions-trigger-writer/SKILL.md).

## Networking basics

- **Inbound**: public endpoint + access restrictions, or private endpoint (+ Front Door / Application Gateway with WAF for
  internet-facing apps).
- **Outbound**: VNet integration (Flex: subnet delegated to `Microsoft.App/environments`, at least /27;
  App Service: delegated to `Microsoft.Web/serverFarms`) to reach private endpoints of databases, Key Vault, Storage.
- **Private DNS zones** (`privatelink.blob.core.windows.net`, `privatelink.database.windows.net`, ...) linked to the VNet.
- Register the `Microsoft.App` resource provider before Flex VNet integration.

## Identity options

| Caller | Mechanism |
|--------|-----------|
| App running in Azure -> Azure service | Managed identity (system- or user-assigned) + RBAC data role |
| GitHub Actions / Azure Pipelines -> Azure | Workload identity federation (OIDC), no secrets |
| Users -> your API | Entra ID (OAuth 2.0 / OIDC), App Service/Container Apps Easy Auth or validate JWTs in code |
| Service outside Azure -> Azure | Workload identity federation if the platform issues OIDC tokens; else certificate-based service principal |

Details: [azure-identity-rbac-designer](../../azure-identity-rbac-designer/SKILL.md).
