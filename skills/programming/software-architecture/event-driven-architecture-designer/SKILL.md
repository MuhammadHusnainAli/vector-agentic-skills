---
name: event-driven-architecture-designer
description: "Design event-driven architectures that stay understandable and correct: choosing event notification, event-carried state transfer, event sourcing or CQRS for each flow, choreography vs orchestration, event design (domain vs integration events, naming, schema, versioning, envelope with IDs and causation), broker topology (Kafka, RabbitMQ, SNS/SQS, EventBridge, Pub/Sub, NATS), delivery guarantees and idempotent consumers, ordering and partition keys, the outbox for reliable publishing, eventual consistency in the UX, dead letters and replay, schema registries and contract tests, observability across async flows, and when request/response is simply better. Reviews designs for events used as remote commands, fat events leaking internal models, dual writes without an outbox, no idempotency, ordering assumptions without partition keys, untraceable choreography chains and missing DLQ ownership. Use when designing or reviewing an event-driven system or adding events between services."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Event-Driven Architecture Designer

Events decouple services in time and knowledge: the publisher doesn't know who listens or whether they are up. That
decoupling comes with costs. Flows become invisible because no code says "after payment, ship". Consistency becomes
eventual. And every consumer must cope with duplicates, reordering and schema changes. "Event-driven" also covers four
different patterns (Fowler) that get conflated. This skill picks the right pattern per flow, designs events as contracts,
and adds the reliability and observability that make asynchronous systems operable.

## Trigger Conditions

Activate this skill when the user:
- Designs an event-driven system or adds events/messaging between services or modules
- Chooses between choreography and orchestration, or between Kafka, RabbitMQ, SNS/SQS, EventBridge
- Has lost, duplicated or out-of-order events, or can't trace what happens after an event
- Designs event schemas and their evolution

Implementation detail: [kafka-producer-consumer-writer](../../backend-apis/kafka-producer-consumer-writer/SKILL.md), [outbox-pattern-implementer](../../backend-apis/outbox-pattern-implementer/SKILL.md), [idempotency-key-designer](../../backend-apis/idempotency-key-designer/SKILL.md).
Event sourcing: [cqrs-event-sourcing-designer](../cqrs-event-sourcing-designer/SKILL.md). Event catalogue: [domain-event-catalog-writer](../domain-event-catalog-writer/SKILL.md). Sagas: [saga-pattern-designer](../saga-pattern-designer/SKILL.md).

## The Four Patterns

| Pattern | What travels | Use when | Cost |
|---------|--------------|----------|------|
| Event notification | "OrderPlaced {orderId}" | Consumers react; may call back for details | Callbacks create runtime coupling |
| Event-carried state transfer | Event with the data consumers need | Consumers keep local copies; no callbacks | Larger events, data duplication |
| Event sourcing | Events are the system of record | Audit, temporal queries, complex domain history | Complexity, versioning, projections |
| CQRS | Separate write and read models (often fed by events) | Read and write needs differ sharply | Eventual consistency, more moving parts |

## Workflow

```
1. FLOWS     -> list business flows; mark which need immediate answers (sync) vs reactions (async)
2. PATTERN   -> pick per flow from the table; choreography for simple reactions, orchestration for multi-step processes
3. EVENTS    -> past-tense facts, owned by the publisher, versioned schemas, envelope (references/event-design.md)
4. TOPOLOGY  -> broker, topics/exchanges, partition keys for ordering, retention, DLQs (references/reliability-and-operations.md)
5. RELIABLE  -> outbox on publish; idempotent consumers; retries with backoff; poison handling
6. UX        -> design for eventual consistency (pending states, optimistic UI, read-your-writes where needed)
7. OBSERVE   -> correlation/causation IDs, tracing across brokers, consumer lag, flow dashboards
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| ED001 | high | Database write + publish without an outbox (lost or phantom events) |
| ED002 | high | Consumers not idempotent under at-least-once delivery |
| ED003 | high | Ordering assumed without partition keys (or across partitions/topics) |
| ED004 | medium | Commands disguised as events ("SendEmail" published to one known consumer) |
| ED005 | medium | Events expose internal tables/ORM models; no schema versioning |
| ED006 | medium | Long choreography chains nobody can trace; no correlation IDs |
| ED007 | medium | No DLQ, or DLQ without an owner, alert and replay procedure |
| ED008 | low | Async used where the caller needs an immediate answer |

## Output

Flow inventory with sync/async and pattern per flow, event definitions, topology, reliability design, consistency and UX
handling, observability plan and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [event-design.md](references/event-design.md) | Domain vs integration events, naming, envelope, payload size, schema evolution, choreography vs orchestration |
| [reliability-and-operations.md](references/reliability-and-operations.md) | Broker choice, delivery guarantees, ordering, outbox, idempotency, DLQs, replay, tracing, testing, sources |
