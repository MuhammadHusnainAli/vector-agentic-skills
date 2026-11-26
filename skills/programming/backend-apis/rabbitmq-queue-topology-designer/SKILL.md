---
name: rabbitmq-queue-topology-designer
description: "Design RabbitMQ topologies that route correctly, survive node failures and stay fast under load: exchange types (direct, topic, fanout, headers) and routing keys, queue types (quorum queues as the default for durability, streams for replay and fan-out, classic queues only for transient data), publisher confirms and mandatory routing, consumer acknowledgements with prefetch (QoS) tuning, dead-letter exchanges, retry with delays (TTL plus DLX chains or delayed exchanges), poison message handling with delivery limits, priority, lazy behaviour and memory alarms, connection and channel management, federation and shovels between clusters, and naming conventions. Reviews topologies for auto-ack consumers, classic mirrored queues, unbounded queues without length limits or TTLs, missing DLX, no publisher confirms, a connection per message and prefetch left unlimited. Use when designing message routing, work queues or pub/sub on RabbitMQ, or debugging lost or stuck messages."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# RabbitMQ Queue Topology Designer

RabbitMQ is a smart router: producers publish to exchanges, bindings decide which queues get each message, and consumers
acknowledge work. Most production incidents come from defaults. Auto-ack loses messages when a consumer dies, unlimited
prefetch floods one consumer while others idle, a queue without limits grows until the broker blocks publishers, and
publishing without confirms loses messages silently. This skill designs the topology (exchanges, bindings, queue types,
dead-lettering, retries) and the client settings that make it reliable.

## Trigger Conditions

Activate this skill when the user:
- Designs exchanges, queues and routing for work queues, pub/sub or RPC on RabbitMQ
- Has lost messages, stuck queues, growing backlogs or memory alarms
- Adds retries, delays, dead-lettering or priorities
- Chooses between RabbitMQ queue types, or between RabbitMQ and Kafka

Kafka: [kafka-producer-consumer-writer](../kafka-producer-consumer-writer/SKILL.md). Job frameworks on top: [background-job-queue-designer](../background-job-queue-designer/SKILL.md), [celery-task-writer](../celery-task-writer/SKILL.md).
Publishing from DB transactions: [outbox-pattern-implementer](../outbox-pattern-implementer/SKILL.md).

## Workflow

```
1. FLOWS     -> list message types: commands (one handler) vs events (many subscribers) (references/topology-patterns.md)
2. EXCHANGES -> one topic exchange per domain for events; direct for commands; routing key conventions
3. QUEUES    -> one queue per consumer service per purpose; quorum queues; length limits; DLX
4. RETRY     -> delayed retry chain or delayed exchange; delivery limit -> parking lot queue
5. CLIENTS   -> publisher confirms + mandatory; manual ack; prefetch tuned; long-lived connections (references/client-settings.md)
6. CAPACITY  -> message rates, sizes, backlog tolerance, node count (3 for quorum), monitoring and alarms
```

## Queue Types

| Type | Use | Notes |
|------|-----|-------|
| Quorum | Default for anything that must not be lost | Raft-replicated; delivery-limit for poison messages; 3 or 5 nodes |
| Stream | Replay, large fan-out, high throughput logs | Consumers track offsets; Kafka-like within RabbitMQ |
| Classic | Transient, non-critical, exclusive/auto-delete reply queues | Classic mirrored queues are removed in RabbitMQ 4.0 |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| RQ001 | high | Consumers with auto-ack for work that matters |
| RQ002 | high | No publisher confirms (or no mandatory flag/returns handling) |
| RQ003 | high | No dead-letter exchange; failed messages requeued forever (hot loop) |
| RQ004 | medium | Classic mirrored queues or non-durable queues for important data |
| RQ005 | medium | Queues without `x-max-length`/TTL where backlog can grow unbounded |
| RQ006 | medium | Prefetch unlimited (or 1 for high-throughput consumers) |
| RQ007 | medium | New connection or channel per publish |
| RQ008 | low | Ad-hoc names; no conventions for exchanges, queues and routing keys |

## Output

Topology diagram (exchanges, bindings, queues, DLX, retry chain), declarations (definitions JSON or code), client
settings, capacity plan, monitoring, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [topology-patterns.md](references/topology-patterns.md) | Work queues, pub/sub, routing, retries and DLX, delays, priorities, RPC, naming, RabbitMQ vs Kafka |
| [client-settings.md](references/client-settings.md) | Confirms, acks, prefetch, connections and channels, code in several languages, monitoring and alarms |
