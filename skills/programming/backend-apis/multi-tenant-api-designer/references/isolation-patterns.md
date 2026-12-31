# Isolation Patterns

## PostgreSQL row-level security (pool model)

```sql
-- Roles: migrations run as the owner; the app never does.
CREATE ROLE app_owner NOLOGIN;
CREATE ROLE app_user LOGIN PASSWORD '...' NOBYPASSRLS;   -- or Entra/IAM auth

CREATE TABLE orders (
  tenant_id  uuid NOT NULL,
  id         uuid NOT NULL DEFAULT gen_random_uuid(),
  number     text NOT NULL,
  customer_id uuid NOT NULL,
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, number),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers (tenant_id, id)  -- can't point at another tenant's row
);
ALTER TABLE orders OWNER TO app_owner;
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;      -- applies to the owner too (defence for misconfigured roles)

CREATE POLICY tenant_isolation ON orders
  USING (tenant_id = current_setting('app.tenant_id', true)::uuid)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::uuid);

GRANT SELECT, INSERT, UPDATE, DELETE ON orders TO app_user;
CREATE INDEX ON orders (tenant_id, created_at DESC);   -- every hot index leads with tenant_id
```

- `current_setting('app.tenant_id', true)` returns NULL when unset, so the policy matches nothing: forgetting to set the
  tenant fails closed (empty results, insert errors), not open.
- Set it per transaction: `SELECT set_config('app.tenant_id', $1, true)` or `SET LOCAL app.tenant_id = '...'`. A plain
  `SET` survives on the pooled connection and leaks into the next request. PgBouncer transaction mode is fine with
  `SET LOCAL`, broken with session `SET`.
- Superusers and roles with `BYPASSRLS` ignore policies; check `SELECT rolname, rolbypassrls FROM pg_roles`.
- Admin/cross-tenant jobs use a separate role with explicit `BYPASSRLS` and audited code paths.
- Performance: the policy predicate is added to every query; keep `tenant_id` first in indexes and use `LEAKPROOF`
  functions in policies only when needed.

## Per-transaction tenant context

### FastAPI + SQLAlchemy 2

```python
from typing import Annotated
from fastapi import Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

async def get_tenant(claims: ClaimsDep) -> TenantContext:
    tenant_id = claims.get("tid")
    if not tenant_id:
        raise HTTPException(403, "token has no tenant")
    return TenantContext(id=tenant_id, tier=await tier_of(tenant_id))

TenantDep = Annotated[TenantContext, Depends(get_tenant)]

async def get_session(tenant: TenantDep, engine: EngineDep):   # EngineDep: Depends(..., scope="lifespan")
    async with AsyncSession(engine_for(tenant, engine)) as session, session.begin():
        await session.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant.id)})
        yield session                                          # commit/rollback at end of request

SessionDep = Annotated[AsyncSession, Depends(get_session)]
```

ORM backstop with `with_loader_criteria`, applied to every SELECT on tenant models:

```python
from sqlalchemy import event
from sqlalchemy.orm import with_loader_criteria

@event.listens_for(Session, "do_orm_execute")
def _tenant_filter(state):
    tenant_id = state.session.info.get("tenant_id")
    if state.is_select and tenant_id and not state.execution_options.get("all_tenants"):
        state.statement = state.statement.options(
            with_loader_criteria(TenantScoped, lambda cls: cls.tenant_id == tenant_id, include_aliases=True))
```

### Node (Prisma client extension)

```ts
export function forTenant(prisma: PrismaClient, tenantId: string) {
  return prisma.$extends({
    query: {
      $allModels: {
        async $allOperations({ args, query }) {
          const [, result] = await prisma.$transaction([
            prisma.$executeRaw`SELECT set_config('app.tenant_id', ${tenantId}, true)`,
            query(args),
          ]);
          return result;
        },
      },
    },
  });
}
// req.db = forTenant(prisma, req.auth.tenantId) in middleware after verifying the JWT
```

### Spring / Hibernate 6

`@TenantId` on the entity field makes Hibernate add the tenant predicate and populate it on insert, using a
`CurrentTenantIdentifierResolver` bean that reads the tenant from the security context. Pair it with RLS by setting
`app.tenant_id` in a connection-acquisition hook (`MultiTenantConnectionProvider`) and resetting it on release.

### Go (pgx)

```go
func WithTenant(ctx context.Context, pool *pgxpool.Pool, tenantID string, fn func(pgx.Tx) error) error {
    return pgx.BeginFunc(ctx, pool, func(tx pgx.Tx) error {
        if _, err := tx.Exec(ctx, "SELECT set_config('app.tenant_id', $1, true)", tenantID); err != nil {
            return err
        }
        return fn(tx)
    })
}
```

## Schema-per-tenant and database-per-tenant

```
tenant_routing(tenant_id PK, tier, region, db_cluster, db_name, schema_name, status, key_id)
```

- Resolve the route once per request (cached a few minutes), then pick the engine/pool for `db_cluster` and set
  `search_path` per transaction (`SET LOCAL search_path = tenant_123, public`).
- Pool sizing: one pool per database multiplies connections; use a pooler (PgBouncer) per cluster and small pools.
  See [database-connection-pool-tuner](../../database-connection-pool-tuner/SKILL.md).
- Schema-per-tenant degrades past a few thousand schemas (catalog size, `pg_dump`, migration time). Database-per-tenant
  needs fleet automation for provisioning, migrations, backups and monitoring.
- Keep global tables (plans, users who belong to many tenants, routing) in a control-plane database, never duplicated
  per tenant.

## Identity across tenants

Users can belong to several tenants. Model `memberships(user_id, tenant_id, role)`; issue tokens per selected tenant
(`tid` claim) or check membership for the requested tenant on every request. Switching tenants re-issues the token.
Entra ID multi-tenant apps: validate the `tid` claim against your tenant registry, not just the issuer pattern.
