---
name: kafka-producer-consumer-writer
description: "Write Kafka producers and consumers that don't lose, duplicate or reorder data unexpectedly, and size topics for high throughput: idempotent producers with acks=all, batching, compression and linger, partition keys for ordering and avoiding hot partitions, consumer groups with cooperative rebalancing and static membership, committing offsets only after processing, at-least-once with idempotent handlers vs exactly-once with transactions, retry topics and dead-letter topics, poison messages, backpressure, schema registry with Avro/Protobuf/JSON Schema, and code in Java, Go, Python, Node.js and .NET. Ships kafka_sizing.py, which turns message rate, size, consumer speed, consumer groups and retention into partition count, consumers per group, storage, network, broker count, recommended settings and catch-up time after an outage. Reviews code for early commits, weak acks, unkeyed ordered data and missing DLQs. Use when writing or reviewing Kafka clients or sizing topics."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Kafka Producer/Consumer Writer

Kafka gives you a durable, ordered, replayable log. Your client code decides whether the guarantees survive. A producer
with `acks=1` loses messages when a leader fails. A consumer that auto-commits before processing loses work on a crash.
A missing key scatters an order's events across partitions so they arrive out of order. One poison message in a loop of
infinite retries stops a partition for days. This skill writes clients with the right settings and failure handling,
and sizes topics with `scripts/kafka_sizing.py`.

## Trigger Conditions

Activate this skill when the user:
- Writes a Kafka producer or consumer in any language, or reviews one
- Sizes partitions, retention or a cluster for a throughput target
- Has lost, duplicated or out-of-order messages, consumer lag or rebalancing storms
- Adds retries, dead-letter topics or exactly-once processing

Publishing from a database transaction: [outbox-pattern-implementer](../outbox-pattern-implementer/SKILL.md). Duplicate handling: [idempotency-key-designer](../idempotency-key-designer/SKILL.md).
RabbitMQ: [rabbitmq-queue-topology-designer](../rabbitmq-queue-topology-designer/SKILL.md). Schema evolution: [protobuf-schema-evolution-checker](../protobuf-schema-evolution-checker/SKILL.md).

## Workflow

```
1. SIZE      -> python scripts/kafka_sizing.py --msgs-per-sec N --msg-bytes B --consumer-rate C --retention-hours H
2. KEY       -> partition key = entity whose events must stay ordered (orderId), high cardinality (references/client-patterns.md)
3. PRODUCE   -> acks=all, idempotence on, compression, linger/batch; handle send errors; schemas via registry
4. CONSUME   -> manual commit after processing (or after the batch); idempotent handler; bounded work per poll
5. FAILURES  -> retry topics with delays, DLQ with headers, alerting; never block a partition forever
6. GROUPS    -> cooperative-sticky assignor, static membership, max.poll settings matched to processing time
7. OPERATE   -> lag per partition, rebalances, DLQ rate, hot partitions (references/operating-at-scale.md)
```

## Delivery Semantics

| Goal | How |
|------|-----|
| No loss | Producer `acks=all` + idempotence, topic RF 3 + `min.insync.replicas=2`; consumer commits after processing |
| No visible duplicates | At-least-once delivery + idempotent consumers (dedupe by event ID or idempotent writes) |
| Exactly-once read-process-write within Kafka | Transactions (`transactional.id`, `read_committed`, send offsets in the transaction) |
| Ordering per entity | Same key -> same partition; one consumer per partition; `max.in.flight` <= 5 with idempotence |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| KF001 | high | Auto-commit enabled with asynchronous or batched processing (commits before work is done) |
| KF002 | high | `acks=0/1` or idempotence disabled for important data |
| KF003 | high | Infinite retry of a failing message blocks the partition; no DLQ |
| KF004 | medium | Ordered data produced without a key, or with a low-cardinality key (hot partitions) |
| KF005 | medium | Slow work inside the poll loop beyond `max.poll.interval.ms` (rebalance storms) |
| KF006 | medium | Consumer not idempotent under at-least-once delivery |
| KF007 | medium | No schema governance (raw JSON without registry or versioning) |
| KF008 | low | Producer created per message; no flush/close on shutdown |

## Sizing Warnings (kafka_sizing.py)

| Code | Meaning |
|------|---------|
| KS001 | Consumers can't keep up at full parallelism |
| KS002 | Messages over 1 MB |
| KS003 | Too many partition replicas per broker |
| KS004 | Replication factor below 3 |
| KS005 | Catch-up after an outage takes too long |

## Scripts

```bash
python scripts/kafka_sizing.py --msgs-per-sec 1000000 --msg-bytes 500 --consumer-rate 20000 --consumer-groups 4 --retention-hours 72
```
Tunables: compression ratio, per-partition MB/s target, growth factor, broker disk and network budgets, outage length.
Exit codes: 0 plan, 1 plan with warnings, 2 bad arguments.

## Output

Topic plan (partitions, RF, retention, configs), producer and consumer code for the stack with settings, retry/DLQ
topology, monitoring, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [client-patterns.md](references/client-patterns.md) | Producer and consumer code (Java, Go, Python, Node, .NET), keys, commits, retries and DLQs, transactions, schemas |
| [operating-at-scale.md](references/operating-at-scale.md) | Lag, rebalancing, hot partitions, scaling consumers, compaction, tiered storage, quotas, incidents |
