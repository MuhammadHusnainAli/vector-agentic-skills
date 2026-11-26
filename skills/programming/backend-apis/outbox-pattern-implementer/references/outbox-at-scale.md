# Outbox at Scale

## Throughput

| Volume | Approach |
|--------|----------|
| Up to ~1k events/s | Single polling relay, batches of 100-1000 |
| ~1k-10k events/s | Sharded polling relays (by hash of aggregate ID), LISTEN/NOTIFY wake-ups, bigger batches |
| 10k+ events/s | CDC (Debezium) or database-native change streams; outbox insert-then-delete |

Write amplification: every business write adds an outbox insert (and an update or delete later). On write-heavy systems
prefer CDC with immediate delete, and keep payloads compact.

## Cleanup

- Delete published rows in batches (`DELETE ... WHERE published_at < now() - interval '1 day' LIMIT 10000`), off-peak.
- Better at scale: partition the outbox by day (`PARTITION BY RANGE (created_at)`) and drop old partitions (no vacuum
  churn).
- Keep a short history for debugging, or archive to object storage.

## Monitoring

| Metric | Alert |
|--------|-------|
| Age of the oldest unpublished event | Above the freshness SLO (e.g. 30 s) |
| Unpublished row count | Growing for N minutes |
| Publish errors | Any sustained rate |
| Relay instances alive | Fewer than expected |
| Consumer duplicate rate (inbox conflicts) | Spikes indicate relay retries or redelivery storms |

## Failure modes

| Failure | Effect | Handling |
|---------|--------|----------|
| Broker down | Events accumulate in the outbox; business writes continue | Relay retries with backoff; lag alert |
| Relay crash mid-batch | Duplicate publish | Consumers dedupe |
| Poison event (can't serialise or broker rejects) | Blocks ordered processing for its aggregate | Move to a dead-letter table after N attempts, alert |
| Database failover | Relay reconnects; CDC resumes from the replication slot (watch slot lag and WAL retention) | |
| Replication slot left behind (CDC) | WAL grows until the disk fills | Monitor slot lag; alert early |

## Ordering guarantees end to end

Per-aggregate order requires: events recorded in commit order per aggregate (same row lock or sequence), relay ordered
per aggregate, broker partitioned by aggregate ID, consumers processing a partition sequentially. Any parallelism per key
along the path breaks it.
