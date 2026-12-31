# Tenant Operations

## Noisy neighbours

| Resource | Control |
|----------|---------|
| API requests | Per-tenant token bucket (limit by plan) plus a global limit; 429 with `Retry-After` |
| Expensive endpoints (exports, search, reports) | Separate, lower per-tenant concurrency limits; async jobs |
| Database | Statement timeouts per role; per-tenant concurrency caps in the app; move heavy tenants to their own database |
| Queues | Fair scheduling: per-tenant queues or partitions with round-robin consumers, or weighted fair queueing; cap in-flight jobs per tenant |
| Storage | Quotas checked at write time (declared size) and reconciled asynchronously |
| Caches | Per-tenant memory budget or key count limits for large tenants |

Watch the top-N tenants by requests, DB time and queue depth; a single tenant above ~20% of a shared resource is a
candidate for a dedicated tier.

## Migrations across tenants

- Pool model: one expand/contract migration; backfills batch by `tenant_id` to keep transactions short.
- Schema/database per tenant: a migration runner that iterates the routing table with bounded parallelism, records
  per-tenant version in the control plane, is idempotent and resumable, and can pause on error rate. Code must run
  against both old and new schema versions while the fleet migrates (expand -> deploy -> contract).
- Canary migrations on internal tenants first.

## Onboarding

1. Create tenant record (status `provisioning`), routing entry, default roles and the first admin membership.
2. Provision tier resources (schema/database/cell, keys, storage prefix) idempotently; mark `active` only after all succeed.
3. Seed configuration; emit `tenant.created`.

## Tier moves (pool -> silo)

Copy data by `tenant_id` to the new store, dual-write or briefly put the tenant read-only, verify row counts and
checksums, flip the routing entry, drain caches, then delete from the source after a retention window.

## Offboarding and deletion

| Step | Detail |
|------|--------|
| Disable | Status `suspended`: block logins and API keys, keep data |
| Export | Customer-requested export (JSON/CSV/Parquet) to a signed URL |
| Retention | Contractual window (e.g. 30-90 days) before deletion |
| Delete | Every store: primary DB rows (batched by `tenant_id`), schema/database drop, object storage prefix, search indexes, caches, queues, analytics copies, logs per policy |
| Backups | Document that backups age out within N days, or use per-tenant keys and destroy the key (crypto-shredding) |
| Proof | Deletion report with counts per store; audit event |

Keep a data inventory listing every store that holds tenant data; deletion code is generated or checked against it.

## Residency and keys

- Residency: place the tenant's cell/database in its region via the routing table; keep cross-region replication and
  telemetry exports from carrying tenant content out of region.
- Per-tenant encryption keys (Azure Key Vault/Managed HSM, AWS KMS, GCP KMS): envelope encryption with a data key per
  tenant; customer-managed keys for enterprise tiers. Revoking the key makes the data unreadable (and is the
  crypto-shredding deletion path).

## Caching

```
t:{tenant_id}:product:{id}             tenant data
t:{tenant_id}:v{config_version}:flags  versioned tenant config (bump version to invalidate)
global:plans                           truly global data only
```
Never derive a cache key only from the URL path when tenant comes from the token: two tenants share `/products/1`.

## Background jobs and events

- Job payload: `{tenant_id, ...ids}`; the worker sets tenant context (DB `app.tenant_id`, logging context) before work
  and fails the job if missing.
- Scheduled jobs that cover all tenants iterate tenants and run one bounded unit per tenant, so one large tenant can't
  block the rest and failures are isolated.
- Events and webhooks carry `tenant_id`; consumers verify that referenced entities belong to that tenant.

## Observability and cost

- Add `tenant.id` to logs and trace attributes; use it as a metric label only for a bounded set (top tenants or tiers),
  otherwise cardinality explodes. Use exemplars/traces for per-tenant drill-down.
- Cost allocation: requests, DB time, storage bytes and egress per tenant, aggregated daily, feeding pricing and tier decisions.

## Leak testing

```python
@pytest.mark.parametrize("method,path", all_tenant_routes())   # generated from the OpenAPI document
def test_cannot_read_other_tenant(client, method, path, tenant_a, tenant_b):
    resource = create_resource_for(tenant_b, path)               # fixture creates data in tenant B
    r = client.request(method, path.format(id=resource.id), headers=auth(tenant_a))
    assert r.status_code in (403, 404)                           # 404 preferred: don't confirm existence
```

- Run every list endpoint as tenant A after seeding tenant B and assert no B IDs appear.
- RLS tests connect as `app_user`, set tenant A, and assert zero rows from tenant B for every tenant table; another test
  asserts that with no tenant set, queries return nothing and inserts fail.
- Add the static audit (`scripts/tenant_query_audit.py`) to CI for raw SQL.
