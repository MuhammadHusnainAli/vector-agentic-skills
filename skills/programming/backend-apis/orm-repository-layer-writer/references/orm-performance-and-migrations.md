# ORM Performance and Migrations

## Loading strategies

| Strategy | When |
|----------|------|
| Join (one query) | To-one relations, small result sets |
| Select-in / batch (second query with `IN`) | To-many relations, lists |
| Projection (only needed columns) | List views, APIs returning summaries |
| Lazy | Rarely; never in loops; consider disabling |

## Bulk operations

| Need | Approach |
|------|----------|
| Insert many rows | Batched multi-row insert (`insert().values([...])`, `createMany`, `saveAll` with `hibernate.jdbc.batch_size`), or `COPY` for very large loads |
| Update many rows by condition | Set-based UPDATE (`ExecuteUpdate`, `update().where()`), not load-modify-save |
| Upsert | `INSERT ... ON CONFLICT (...) DO UPDATE` / `ON DUPLICATE KEY UPDATE`; ORM upsert APIs |
| Export millions of rows | Server-side cursors / streaming (`yield_per`, `stream()`), keyset batches |

## When to use raw SQL

Reporting with CTEs and window functions, complex upserts, keyset pagination the ORM can't express, bulk operations,
hot paths where ORM overhead shows up in profiles. Keep it inside repositories with parameter binding.

## Query hygiene

- Log slow queries with the originating repository method (query comments / `sqlcommenter`).
- EXPLAIN hot repository queries in CI on realistic data; check index usage.
- Avoid functions on indexed columns in WHERE (`lower(email) = ...` needs an expression index).

## Zero-downtime migrations (expand / contract)

| Change | Safe approach (PostgreSQL) |
|--------|----------------------------|
| Add column | Nullable or with a constant default (fast in PG 11+); backfill in batches |
| Add NOT NULL | Add `CHECK (col IS NOT NULL) NOT VALID`, validate, then set NOT NULL |
| Add index | `CREATE INDEX CONCURRENTLY` (outside a transaction) |
| Rename column | Add new, dual-write, backfill, switch reads, drop old later |
| Change type | New column + backfill + switch |
| Drop column | Stop reading/writing in code first (ORM may still select it), then drop |
| Add foreign key | `NOT VALID` then `VALIDATE CONSTRAINT` |

Set `lock_timeout` (e.g. 2-5 s) in migrations so they fail instead of queueing behind long transactions and blocking
traffic. MySQL: online DDL (`ALGORITHM=INPLACE, LOCK=NONE`) or gh-ost/pt-online-schema-change for large tables.

## Testing

- Integration tests against the same engine and version as production (Testcontainers), not SQLite stand-ins.
- Transaction-per-test rollback for speed; factories for data.
- Query-count assertions for list methods; tests for tenant isolation and optimistic-lock conflicts.
