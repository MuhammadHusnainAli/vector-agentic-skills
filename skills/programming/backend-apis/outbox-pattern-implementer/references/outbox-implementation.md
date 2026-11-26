# Outbox Implementation

## Schema (PostgreSQL)

```sql
CREATE TABLE outbox (
  id              uuid PRIMARY KEY,                 -- event ID (UUIDv7 keeps inserts index-friendly)
  aggregate_type  text NOT NULL,                    -- 'order'
  aggregate_id    text NOT NULL,                    -- partition key
  event_type      text NOT NULL,                    -- 'order.created'
  event_version   int  NOT NULL DEFAULT 1,
  payload         jsonb NOT NULL,
  headers         jsonb NOT NULL DEFAULT '{}',      -- traceparent, tenant, causation/correlation IDs
  created_at      timestamptz NOT NULL DEFAULT now(),
  published_at    timestamptz
);
CREATE INDEX outbox_unpublished ON outbox (created_at) WHERE published_at IS NULL;
```

## Write side

```python
with db.transaction():
    order = orders.insert(...)
    db.execute("INSERT INTO outbox (id, aggregate_type, aggregate_id, event_type, payload, headers) VALUES (%s,%s,%s,%s,%s,%s)",
               (uuid7(), "order", order.id, "order.created", json.dumps(to_event(order)),
                json.dumps({"traceparent": current_traceparent()})))
```
Hide this behind a domain-events helper so every use case records events the same way.

## Polling relay

```sql
-- claim a batch (several relays can run in parallel)
SELECT id, aggregate_id, event_type, payload, headers FROM outbox
WHERE published_at IS NULL
ORDER BY created_at
FOR UPDATE SKIP LOCKED
LIMIT 500;
```
```
loop:
  begin
  rows = claim batch
  for rows: produce to broker with key = aggregate_id, headers = event id/type/version
  flush and wait for broker acks
  UPDATE outbox SET published_at = now() WHERE id = ANY(:ids)
  commit
  sleep briefly if the batch was empty (or LISTEN/NOTIFY to wake immediately)
```
If the relay crashes after publishing but before commit, the batch is published again: consumers dedupe by event ID.

Ordering: with several parallel relays, two events of one aggregate can be claimed by different relays. Either run one
relay per shard of aggregate IDs (`hash(aggregate_id) % N = shard`), or a single relay at moderate volumes.

## CDC with Debezium

```json
{
  "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
  "plugin.name": "pgoutput",
  "table.include.list": "public.outbox",
  "transforms": "outbox",
  "transforms.outbox.type": "io.debezium.transforms.outbox.EventRouter",
  "transforms.outbox.table.field.event.key": "aggregate_id",
  "transforms.outbox.route.by.field": "aggregate_type",
  "transforms.outbox.route.topic.replacement": "${routedByValue}.events"
}
```
With CDC the outbox rows can be deleted right after insert (in the same transaction or soon after): the WAL carries the
event.

## Inbox (consumer deduplication)

```sql
CREATE TABLE inbox (event_id uuid PRIMARY KEY, received_at timestamptz DEFAULT now());
-- in the consumer's transaction:
INSERT INTO inbox (event_id) VALUES (:id) ON CONFLICT DO NOTHING;   -- 0 rows -> duplicate, skip
-- apply the change in the same transaction, then commit and ack the message
```
Clean the inbox after the broker's maximum redelivery window.
