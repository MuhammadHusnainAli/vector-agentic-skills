# Operating Kafka at Scale

## Partitions and keys

- Partition count is hard to reduce and changing it remaps keys (ordering breaks for in-flight keys): size with headroom
  (`kafka_sizing.py --growth`).
- Hot partitions: one key (a large tenant) dominates. Fixes: key by a finer entity (tenant + order), salt the key for
  events that don't need total ordering, or a dedicated topic for the largest tenants.
- Consumers per group > partitions = idle consumers. Scale consumers up to the partition count, beyond that add
  partitions or make processing faster (batching, async I/O within ordering constraints).

## Lag

- Monitor lag per partition and in time ("how old is the oldest unprocessed message"), not just message counts.
- Alert on lag growing for N minutes and on time-lag beyond the SLO.
- Autoscale consumers on lag (KEDA Kafka scaler) up to the partition count.

## Rebalancing

| Problem | Fix |
|---------|-----|
| Every deploy pauses consumption | Cooperative-sticky assignor + static membership (`group.instance.id`) |
| Rebalances during slow processing | Lower `max.poll.records` or raise `max.poll.interval.ms`; move slow work off the poll thread with bounded queues and commit carefully |
| Consumers flapping | Check session timeouts, GC pauses, CPU throttling |

## Topic types

| Type | Settings |
|------|----------|
| Event stream (history) | Time retention (days), possibly tiered storage for long history |
| Changelog / latest state per key | `cleanup.policy=compact` (+ delete for bounded size); tombstones for deletes |
| Commands / work queue | Short retention; consider a queue (Kafka share groups / queues, RabbitMQ, SQS) if per-message acks and competing consumers matter more than replay |

## Capacity and protection

- Client quotas (produce/fetch byte rate per client ID) so one producer can't saturate brokers.
- Rack awareness for replicas; spread leaders.
- Tiered storage (KIP-405) moves old segments to object storage: long retention without huge broker disks.
- KRaft mode (no ZooKeeper) is the standard for new clusters.

## Incidents

| Symptom | Likely cause |
|---------|--------------|
| Producer timeouts | Under-replicated partitions, min.insync.replicas not met, broker overload |
| Lag growing on one partition | Hot key or poison message retried in place |
| Duplicates downstream | Consumer crashed after side effect, before commit: make handlers idempotent |
| Out-of-order events | Missing key, retries through retry topics, or `max.in.flight` > 5 without idempotence |
