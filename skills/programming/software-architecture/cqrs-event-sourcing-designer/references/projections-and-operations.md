# Projections and Operations

## Projection rules

- One read model per use case/screen; denormalised; can be any store (SQL, Elasticsearch, Redis).
- Handlers idempotent: store the last processed position (checkpoint) in the same transaction as the read model update,
  or make updates idempotent by event ID/version.
- Rebuildable: drop and replay from the start; measure rebuild time and keep it acceptable (hours, not weeks).
- Blue-green rebuilds: build v2 alongside v1, switch reads when caught up.

## PostgreSQL event store (minimal)

```sql
CREATE TABLE events (
  global_position bigserial PRIMARY KEY,
  stream_id text NOT NULL,
  version int NOT NULL,
  type text NOT NULL,
  data jsonb NOT NULL,
  metadata jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (stream_id, version)                    -- optimistic concurrency
);
CREATE TABLE checkpoints (projection text PRIMARY KEY, position bigint NOT NULL);
```
Caveat: `bigserial` positions can commit out of order under concurrent transactions; subscribers must handle gaps
(wait for in-flight transactions, e.g. using `pg_snapshot_xmin`/transaction IDs) or use a single-writer appender.

## Consistency in UIs

| Technique | Use |
|-----------|-----|
| Return the new state/version from the command | UI shows the result immediately |
| Read-your-writes: wait until projection position >= command's position | Critical screens |
| Optimistic UI | Show pending state, reconcile |
| Polling/SSE for projection updates | Dashboards |

## Operations

| Metric | Alert |
|--------|-------|
| Projection lag (head position - checkpoint) | Above seconds-to-minutes SLO |
| Projection errors / stuck position | Any |
| Stream length distribution | Very long streams (consider closing books/snapshots) |
| Store size growth | Capacity planning, archiving |
| Append conflicts rate | Hot aggregates |

Runbook entries: rebuild a projection, skip/park a poison event, replay from position, upcaster deployment order (deploy
readers before writers).
