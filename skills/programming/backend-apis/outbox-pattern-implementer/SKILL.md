---
name: outbox-pattern-implementer
description: "Implement the transactional outbox so database changes and the events or messages describing them never disagree: why dual writes (commit then publish) lose or invent events, the outbox table written in the same transaction, relaying by polling with FOR UPDATE SKIP LOCKED or by change data capture (Debezium, logical replication, DynamoDB Streams), ordering per aggregate, at-least-once publishing with idempotent consumers and the inbox pattern for deduplication, event envelopes (ID, type, version, aggregate, timestamps, trace context), retention and cleanup, throughput tuning and partitioning of the relay for very high event rates, monitoring relay lag, and code for PostgreSQL, MySQL with Kafka, RabbitMQ or SNS/SQS in several languages. Reviews code for dual writes, reordering relays, missing deduplication and unbounded outbox growth. Use when services must publish events or messages reliably alongside database writes."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Outbox Pattern Implementer

"Save the order, then publish OrderCreated" looks harmless. If the process dies between the two, the order exists and
nobody hears about it. Publishing first and committing second is worse: consumers act on an order that was rolled back.
There is no distributed transaction across your database and your broker. The outbox makes the event part of the
database transaction, and a relay publishes it afterwards, at least once. This skill implements both halves, plus
deduplication on the consumer side.

## Trigger Conditions

Activate this skill when the user:
- Publishes events or messages after database writes (Kafka, RabbitMQ, SNS/SQS, webhooks)
- Has missing or phantom events, or inconsistency between services
- Builds event-driven microservices, sagas or CQRS read models
- Chooses between a polling relay and change data capture

Kafka clients: [kafka-producer-consumer-writer](../kafka-producer-consumer-writer/SKILL.md). Consumer deduplication: [idempotency-key-designer](../idempotency-key-designer/SKILL.md). Job enqueueing in the
same transaction: [background-job-queue-designer](../background-job-queue-designer/SKILL.md).

## Workflow

```
1. TABLE     -> outbox table with event envelope columns (references/outbox-implementation.md)
2. WRITE     -> in the same transaction as the business change, insert the event row
3. RELAY     -> polling relay (SKIP LOCKED batches) or CDC (Debezium outbox event router)
4. ORDER     -> per-aggregate ordering: partition key = aggregate ID; relay preserves order per key
5. CONSUME   -> idempotent consumers; inbox table keyed by event ID
6. CLEAN     -> delete or archive published rows; partition by time for cheap drops
7. MONITOR   -> relay lag (oldest unpublished event age), publish errors, outbox size (references/outbox-at-scale.md)
```

## Choosing the Relay

| Relay | Pros | Cons | Fits |
|-------|------|------|------|
| Polling (`SELECT ... FOR UPDATE SKIP LOCKED`) | Simple, no extra infrastructure | Polling load; latency = poll interval | Up to thousands of events/s |
| CDC (Debezium on WAL/binlog) | Low latency, no polling, scales very high | Kafka Connect to operate; schema of the outbox matters | High volume, Kafka already in place |
| Database-native (DynamoDB Streams, Cosmos change feed) | Managed | Platform-specific | Those databases |

## Rules

| Rule | Why |
|------|-----|
| Business change and outbox insert in one transaction | Atomicity is the whole point |
| Event ID generated at write time, carried to consumers | Deduplication everywhere downstream |
| Partition/route by aggregate ID | Per-aggregate ordering |
| Relay publishes at least once; marks rows published after broker ack | No loss; duplicates handled by consumers |
| Consumers are idempotent (inbox or natural idempotency) | At-least-once delivery |
| Outbox rows are cleaned up on a schedule | Unbounded tables slow the relay |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| OB001 | high | Publish after commit (or before) without an outbox: lost or phantom events |
| OB002 | high | Relay can publish events of one aggregate out of order |
| OB003 | high | Consumers not idempotent under at-least-once delivery |
| OB004 | medium | Outbox never cleaned up |
| OB005 | medium | No monitoring of relay lag or stuck rows |
| OB006 | medium | Event payload not versioned, no event ID or trace context |
| OB007 | low | Relay polls without SKIP LOCKED (multiple relays block each other) or with tiny batches |

## Output

Outbox schema, write-side code, relay implementation (or Debezium configuration), consumer inbox, cleanup job, metrics
and alerts, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [outbox-implementation.md](references/outbox-implementation.md) | Schema, envelope, write code, polling relay SQL and loop, Debezium outbox router config, inbox pattern |
| [outbox-at-scale.md](references/outbox-at-scale.md) | Throughput, partitioned relays, ordering, cleanup with partitions, lag monitoring, failure modes |
