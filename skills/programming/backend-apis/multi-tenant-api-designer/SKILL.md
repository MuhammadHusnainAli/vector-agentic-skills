---
name: multi-tenant-api-designer
description: "Design multi-tenant SaaS backends where one tenant never sees another's data: pool (shared schema with tenant_id), bridge (schema per tenant) and silo (database or deployment per tenant) models, tenant resolution from a signed token claim, isolation in depth with PostgreSQL row-level security (SET LOCAL app.tenant_id, FORCE ROW LEVEL SECURITY), ORM global filters and repository guards, tenant-scoped keys and constraints, noisy-neighbour controls (per-tenant limits, quotas, fair queues), per-tenant keys and data residency, migrations across tenants, onboarding, offboarding and verified deletion, tenant-namespaced caches, jobs and events, per-tenant observability, and cross-tenant leak tests. Ships tenant_query_audit.py, which finds SQL on tenant tables without a tenant predicate, tenant IDs interpolated into SQL and tables missing RLS policies. Use when building SaaS or B2B APIs, adding organisations or workspaces, or reviewing tenant isolation."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Multi-Tenant API Designer

A cross-tenant leak is the incident that ends B2B deals. It rarely comes from a dramatic exploit: it is one query that
forgot `WHERE tenant_id = ?`, a cache key without the tenant in it, a background job that ran with no tenant set, or a
tenant ID taken from a header the client controls. The defence is to choose a tenancy model on purpose, resolve the
tenant from something the client can't forge, and enforce isolation in more than one layer, so a single mistake in
application code is caught by the database. This skill designs that structure and audits code for the usual leaks.

## Trigger Conditions

Activate this skill when the user:
- Builds a SaaS or B2B API with organisations, workspaces, accounts or tenants
- Chooses between shared schema, schema-per-tenant and database-per-tenant
- Adds row-level security, tenant filters or tenant-aware caching and jobs
- Handles enterprise requirements: dedicated infrastructure, data residency, customer-managed keys, deletion proofs
- Reviews code for cross-tenant data exposure or noisy-neighbour problems

Authorization inside a tenant: [rbac-permission-model-designer](../rbac-permission-model-designer/SKILL.md). Token
claims: [jwt-auth-flow-implementer](../jwt-auth-flow-implementer/SKILL.md),
[oauth2-oidc-integration-guide](../oauth2-oidc-integration-guide/SKILL.md). Per-tenant limits:
[api-rate-limit-handler-writer](../api-rate-limit-handler-writer/SKILL.md). FastAPI dependencies for tenant context:
[fastapi-dependency-injection-designer](../../fastapi/fastapi-dependency-injection-designer/SKILL.md).

## Tenancy Models

| Model | Isolation | Cost per tenant | Ops at 10,000 tenants | Fits |
|-------|-----------|-----------------|-----------------------|------|
| Pool: shared tables + `tenant_id` | Logical (RLS + app filters) | Lowest | One schema, one migration | Most SaaS, many small tenants |
| Bridge: schema per tenant | Schema boundary, shared DB | Low-medium | Migrations x N schemas, catalog bloat past a few thousand | Mid-size tenants needing restore/export per tenant |
| Silo: database per tenant | Strong, per-tenant backup/restore/keys | High | Fleet automation required | Regulated or large enterprise tenants |
| Silo: deployment (cell/stamp) per tenant | Strongest, separate compute | Highest | Many deployments | Data residency, contractual isolation |

Mix them: pool by default, with a tenant routing table that can point an enterprise tenant at its own database or
cell. Design the code against a `TenantContext` so moving a tenant between tiers is configuration, not a rewrite.

## Resolve the Tenant

| Source | Use |
|--------|-----|
| Signed token claim (`tid`, `org_id`) verified by the API | Primary source of truth |
| Subdomain / custom domain | Routing and login UX; map to tenant, then require the token's tenant to match |
| `X-Tenant-ID` header | Only to select among tenants the token already grants (multi-org users); never alone |
| Path segment `/orgs/{org_id}/...` | Fine for resource addressing; still check membership |

Resolve once in middleware or a dependency, put it in a request-scoped context, and reject requests whose tenant
sources disagree (403, logged as a security event).

## Isolation in Depth

| Layer | Mechanism |
|-------|-----------|
| Database | PostgreSQL RLS policy `USING (tenant_id = current_setting('app.tenant_id')::uuid)` with `FORCE ROW LEVEL SECURITY`; app connects as a non-owner role without `BYPASSRLS` |
| Transaction | `SET LOCAL app.tenant_id = $1` (or `set_config(..., true)`) at the start of every transaction, so pooled connections never carry it over |
| ORM | Global filter (SQLAlchemy `with_loader_criteria`, Hibernate `@TenantId`/filters, EF Core global query filters, Prisma client extension) |
| Repository | Every method takes `TenantContext`; no raw `session.query(Model)` outside repositories |
| Keys and constraints | Composite keys and uniques include `tenant_id`; foreign keys include `tenant_id` so a row can't reference another tenant's row |
| Cache | Keys prefixed `t:{tenant_id}:`; never cache tenant data under a global key |
| Storage | Object keys prefixed by tenant; per-tenant SAS/presigned scope |
| Async | Jobs, events and outbox rows carry `tenant_id`; workers set the context before touching data and refuse jobs without it |
| Search / analytics | Tenant filter enforced by the query layer (index-per-tenant or filtered aliases), not by callers |

## Workflow

```
1. MODEL     -> pool / bridge / silo per tier; tenant routing table (references/isolation-patterns.md)
2. RESOLVE   -> tenant from verified token claim; membership check; TenantContext per request
3. ENFORCE   -> RLS + ORM filter + repository guard; tenant-scoped keys and FKs
4. AUDIT     -> python scripts/tenant_query_audit.py src/ migrations/ --tenant-tables orders,invoices,...
5. FAIRNESS  -> per-tenant rate limits, quotas, queue fairness, pool partitioning (references/tenant-operations.md)
6. LIFECYCLE -> onboarding, tier moves, export, offboarding and verified deletion, residency, keys
7. TEST      -> two-tenant leak tests on every endpoint; RLS tests as the app role
8. OBSERVE   -> tenant_id on logs, traces and metrics (bounded cardinality), cost per tenant
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| MT001 | high | Tenant taken from a client header, query parameter or body without verifying it against the token |
| MT002 | high | Queries on tenant tables without a tenant predicate and no RLS backstop |
| MT003 | high | App connects as the table owner or a `BYPASSRLS` role, so RLS does nothing |
| MT004 | high | Tenant context set with session-level `SET` on pooled connections (leaks to the next request) |
| MT005 | high | Background jobs or event consumers run without tenant context |
| MT006 | medium | Cache keys, object keys or search queries not namespaced by tenant |
| MT007 | medium | Unique constraints and foreign keys without `tenant_id` (collisions, cross-tenant references) |
| MT008 | medium | No per-tenant rate limits or quotas; one tenant can starve the rest |
| MT009 | medium | No automated cross-tenant access tests |
| MT010 | low | Logs and traces lack tenant ID, or use it as an unbounded metric label |

## Output

Tenancy model per tier with reasons, tenant resolution flow, schema and RLS policies, ORM/repository code for the stack,
cache/job/event conventions, noisy-neighbour controls, lifecycle runbooks, leak tests, and audit findings.

## Scripts

```bash
python scripts/tenant_query_audit.py src/ migrations/ --tenant-tables orders,invoices,customers
python scripts/tenant_query_audit.py app/ db/ --config tenant_tables.txt --tenant-column org_id --json
```
Scans `.sql`, `.py`, `.ts/.tsx/.js/.mjs`. Codes MTA001-MTA009 (missing tenant predicates, UPDATE/DELETE without WHERE,
INSERT without the tenant column, interpolated tenant IDs, missing RLS/policies/FORCE, tenant tables without the tenant
column, uniques without it). Exit codes: 0 clean, 1 high/medium findings, 2 bad input. It reads SQL text statically, so
ORM queries need the ORM global filter review in references/isolation-patterns.md.

## Additional Resources

| File | Content |
|------|---------|
| [isolation-patterns.md](references/isolation-patterns.md) | RLS setup and roles, per-transaction tenant context in FastAPI/SQLAlchemy, Express/Prisma, Spring/Hibernate, Go; schema- and database-per-tenant routing; keys and constraints |
| [tenant-operations.md](references/tenant-operations.md) | Noisy neighbours, quotas and fair queues, migrations across tenants, onboarding/offboarding and deletion, residency and keys, caching, jobs, observability, leak testing |
