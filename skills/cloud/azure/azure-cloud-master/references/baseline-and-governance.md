# Baseline, Governance and Cost

## Landing zones

A landing zone is the pre-built platform (management groups, policies, identity, networking, monitoring) that application
subscriptions land in. Cloud Adoption Framework reference:

```
Tenant root
└── <org> (intermediate root MG)        policies: allowed regions, required tags, Defender plans
    ├── Platform
    │   ├── Identity        (domain controllers, if any)
    │   ├── Management      (central Log Analytics, Automation)
    │   └── Connectivity    (hub VNet / Virtual WAN, Firewall, DNS, ExpressRoute/VPN)
    ├── Landing zones
    │   ├── Corp            (private, peered to hub, no public endpoints)
    │   └── Online          (internet-facing apps behind Front Door/App Gateway WAF)
    ├── Sandbox             (experiments, budget-capped, no hub connectivity)
    └── Decommissioned
```

Small teams: start with one management group, separate prod and non-prod subscriptions, a policy initiative, central
logging, and grow into the full structure. Accelerators: Azure Landing Zones Bicep/Terraform modules (AVM pattern modules).

## Well-Architected Framework pillars

| Pillar | Questions to answer | Typical Azure controls |
|--------|--------------------|------------------------|
| Reliability | RTO/RPO? Zone or region failure? | Zone-redundant SKUs, health probes, retries with backoff, geo-replication, backups tested |
| Security | Who can do what? Where are secrets? | Managed identity, least-privilege RBAC, Key Vault, private endpoints, Defender for Cloud, WAF |
| Cost Optimization | Is spend tied to value? | Budgets, tags, autoscale max, reservations/savings plans, right-sizing, scale to zero |
| Operational Excellence | Can we deploy and recover safely? | IaC, pipelines, what-if, slots/revisions, runbooks, alerts with owners |
| Performance Efficiency | Does it meet latency/throughput at peak? | Load tests, caching, async messaging, CDN/Front Door, right plan/SKU |

Run the Azure Well-Architected Review assessment and Azure Advisor recommendations per workload.

## Security baseline checklist

- [ ] Every app uses managed identity; no storage account keys, SQL passwords or Service Bus SAS in app settings
- [ ] `allowSharedKeyAccess: false` on storage accounts that don't need keys (Functions host storage works with identity)
- [ ] Key Vault: RBAC authorization, soft delete + purge protection, private endpoint or firewall
- [ ] HTTPS only, minimum TLS 1.2, FTP state disabled, SCM/FTP basic auth publishing credentials disabled
- [ ] Data services: public network access disabled + private endpoints, or firewall allowlists
- [ ] Entra-only authentication for Azure SQL / PostgreSQL where supported
- [ ] Diagnostic settings to Log Analytics for every resource; activity log exported
- [ ] Defender for Cloud plans enabled for the resource types in use; secure score reviewed
- [ ] CI uses OIDC federation; no client secrets or publish profiles stored in the repo/pipeline
- [ ] Resource locks (`CanNotDelete`) on production data stores and shared networking
- [ ] Azure Policy: allowed locations, required tags, deny public blob access, require HTTPS on storage, audit
      Function/App Service apps without managed identity

## Policy starter set (built-in definitions)

| Policy | Effect |
|--------|--------|
| Allowed locations | Deny |
| Require a tag and its value on resource groups | Deny |
| Inherit a tag from the resource group if missing | Modify |
| Storage accounts should prevent shared key access | Audit/Deny |
| Storage account public access should be disallowed | Deny |
| Function apps should only be accessible over HTTPS | Audit |
| App Service apps should use managed identity | AuditIfNotExists |
| Key Vaults should have deletion protection enabled | Audit |
| Azure SQL Database should have Microsoft Entra-only authentication enabled | Audit |

## Cost management

- Budgets per subscription and resource group with action groups at 50/80/100% of forecast.
- Cost analysis grouped by tag (`app`, `env`, `costCenter`); export daily to storage for FinOps tooling.
- Commitments: Azure savings plan for compute (flexible across services) or reservations (specific SKU/region) for steady
  baseload; none for spiky serverless.
- Serverless levers: Flex Consumption instance memory (smaller = cheaper per second, fewer concurrent executions),
  always-ready counts (billed continuously), maximum instance count as a cost ceiling.
- Non-prod: auto-shutdown VMs, scale Container Apps to zero, `azd down` ephemeral environments, dev/test pricing.
- Log Analytics is often a top cost: sampling in Application Insights, basic/auxiliary logs tables, retention per table,
  daily cap on non-prod workspaces.

## Operational readiness

- Runbooks for: failed deployment rollback, secret rotation, region outage, quota exhaustion (Flex core quota, vCPU).
- Alerts: availability tests, HTTP 5xx rate, dependency failures, queue/DLQ depth, CPU/memory saturation, budget.
- Change control: PR review + `what-if`/`terraform plan` output attached; protected environments with approvals.
