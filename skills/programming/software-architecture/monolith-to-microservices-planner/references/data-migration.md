# Data Migration

## Principle

Code and data move together. A service that reads the monolith's tables is coupled to the monolith's schema and release
cycle; the migration isn't done until the service owns its data.

## Steps for one extraction

1. **Identify** the tables the capability writes and the tables it reads.
2. **Encapsulate** in the monolith: route all access to those tables through one module (repository) so other code
   stops touching them directly.
3. **Expose**: the monolith gets data via the module's API, not SQL joins.
4. **Copy**: create the service's database; sync data (dual writes behind the module, or CDC from the monolith tables).
5. **Switch the writer**: the service becomes the system of record; the monolith reads via API or a replicated copy.
6. **Remove** the old tables (after a period with no reads).

## Sync strategies

| Strategy | Pros | Cons |
|----------|------|------|
| CDC (Debezium, DMS) | No monolith code changes; reliable ordering per table | Exposes table structure as a contract; transform needed |
| Outbox events from the monolith | Domain-level events | Requires monolith changes |
| Dual writes | Simple | Inconsistency on partial failure; avoid without outbox |
| Batch ETL | Easy for reporting | Stale |

## Foreign keys and joins

- Cross-service foreign keys become IDs without constraints; validate on write via API or accept eventual consistency
  with reconciliation jobs.
- Joins become API composition or local read models.

## Reporting

Reports that joined everything move to a warehouse fed by CDC/events from each service. Don't let reporting needs keep a
shared database alive.

## Cutover safety

Reconciliation jobs comparing old and new data during dual-run; feature flag for reads; keep the old path for a defined
period; data migration scripts idempotent and resumable.
