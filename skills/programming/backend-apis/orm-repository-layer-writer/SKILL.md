---
name: orm-repository-layer-writer
description: "Write a data access layer with an ORM or query builder (SQLAlchemy, Django ORM, Prisma, TypeORM, Drizzle, Hibernate/JPA, Entity Framework Core, GORM, sqlc, Ecto, ActiveRecord) that stays fast and testable: repositories per aggregate returning domain objects, explicit transactions and unit of work, eager loading to prevent N+1, selecting only needed columns, keyset pagination, bulk inserts and updates, upserts, optimistic locking with version columns, avoiding lazy loading outside sessions, raw SQL where the ORM gets in the way, tenant scoping enforced centrally, read/write routing, migrations that don't lock tables, and testing with real databases. Reviews code for N+1 queries, lazy loads in loops, SELECT *, unbounded queries, transactions spanning network calls, business logic in models, missing indexes for repository queries and tenant filters left to callers. Use when building or reviewing a repository or data access layer."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# ORM Repository Layer Writer

ORMs make the first 80% of data access trivial, and the last 20% is where production incidents come from. A lazy-loaded
relationship in a loop becomes 500 queries. `findAll()` without a limit returns a million rows. A transaction stays open
across an HTTP call to a payment provider. Every caller is trusted to remember the `tenant_id` filter. A repository layer
puts these decisions in one place, with intention-revealing methods, explicit loading, bounded queries and enforced
scoping, and with tests against a real database.

## Trigger Conditions

Activate this skill when the user:
- Builds or refactors a repository/data access layer on an ORM or query builder
- Has slow endpoints caused by ORM queries, N+1s or lazy loading errors
- Needs transactions, optimistic locking, bulk operations or multi-tenant scoping
- Plans zero-downtime schema migrations

N+1 in GraphQL: [graphql-dataloader-n-plus-one-fixer](../graphql-dataloader-n-plus-one-fixer/SKILL.md). Caching: [cache-aside-pattern-implementer](../cache-aside-pattern-implementer/SKILL.md). Pools:
[database-connection-pool-tuner](../database-connection-pool-tuner/SKILL.md). Replicas: [read-replica-routing-designer](../read-replica-routing-designer/SKILL.md).

## Workflow

```
1. AGGREGATES -> one repository per aggregate root; methods named for use cases (references/repository-patterns.md)
2. QUERIES    -> explicit columns, explicit eager loading, limits and keyset pagination on every list
3. WRITES     -> unit of work; transactions owned by the application service; optimistic locking where contention exists
4. BULK       -> batch inserts/updates/upserts; streaming for exports
5. SCOPING    -> tenant filter applied by the repository (or RLS), never by callers
6. SQL        -> drop to SQL/query builder for reports, CTEs, window functions; keep it in the repository
7. MIGRATIONS -> expand/contract, concurrent index builds (references/orm-performance-and-migrations.md)
8. TEST       -> integration tests on the real database engine (Testcontainers), query-count assertions
```

## Rules

| Rule | Why |
|------|-----|
| Repositories return domain objects or DTOs, not query objects | Callers can't add unbounded queries or lazy loads |
| Every list method is bounded (limit + cursor) | No accidental full-table reads |
| Loading strategy is explicit per method | Prevents N+1 and lazy loading after the session closes |
| Transactions are short and contain no network calls | Long transactions hold locks and connections |
| Version column for optimistic locking on contended entities | Lost updates disappear |
| Tenant scoping inside the repository (or database RLS) | Cross-tenant leaks are the worst bug class |
| Every repository query has a supporting index | Check with EXPLAIN in CI for hot queries |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| OR001 | high | N+1: lazy relationship access in loops |
| OR002 | high | Unbounded queries (`findAll`, `.all()` without limit) on growing tables |
| OR003 | high | Tenant filter left to callers |
| OR004 | high | Transaction open across external calls |
| OR005 | medium | `SELECT *` / full entities loaded for list views needing a few columns |
| OR006 | medium | Row-by-row inserts/updates for bulk work |
| OR007 | medium | No optimistic locking on contended updates (lost updates) |
| OR008 | medium | Migrations that lock large tables (non-concurrent index, column rewrite) |
| OR009 | low | Query objects leaking out of the repository layer |

## Output

Repository interfaces and implementations for the stack, transaction handling, loading strategies, bulk operations,
scoping, migrations plan, tests and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [repository-patterns.md](references/repository-patterns.md) | Repository and unit of work, examples in SQLAlchemy, Prisma, JPA, EF Core and GORM, optimistic locking, scoping |
| [orm-performance-and-migrations.md](references/orm-performance-and-migrations.md) | Loading strategies, projections, bulk operations, upserts, streaming, raw SQL, safe migrations, testing |
