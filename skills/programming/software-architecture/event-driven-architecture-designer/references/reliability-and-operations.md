# Reliability and Operations

## Broker choice

| Broker | Model | Strengths | Watch |
|--------|-------|-----------|-------|
| Kafka (MSK, Confluent, Redpanda) | Partitioned log, retention, replay | Throughput, ordering per key, replay, stream processing | Operations, partition planning, consumer group rebalances |
| RabbitMQ | Queues + exchanges routing | Flexible routing, per-message acks, priorities | Replay not native (streams feature helps), throughput lower |
| SNS + SQS | Fan-out + queues | Managed, simple, cheap at moderate scale | Ordering only with FIFO, limited replay |
| EventBridge | Event bus with rules | Content-based routing, SaaS integrations, archive/replay | Latency, throughput quotas |
| Google Pub/Sub, Azure Service Bus/Event Hubs | Managed | Integrated with their clouds | Feature differences in ordering and replay |
| NATS JetStream | Lightweight streams | Low latency, simple ops | Smaller ecosystem |

## Guarantees

- Practically everything is at-least-once: design consumers for duplicates.
- "Exactly-once" holds only inside specific boundaries (Kafka transactions read-process-write within Kafka). Effects on
  other systems need idempotency.

## Ordering

Order exists only per partition/key (Kafka key, SQS FIFO message group, Pub/Sub ordering key). Choose the key as the
entity whose events must be ordered (orderId). Consumers should tolerate gaps via version numbers per entity, ignoring
stale updates.

## Reliable publishing

Transactional outbox (write event row in the same DB transaction; relay publishes) or CDC on the outbox table. Never
"commit then publish" or "publish then commit".

## Idempotent consumers

Processed-message table keyed by event ID in the same transaction as the side effect, or naturally idempotent operations
(upsert by version). See idempotency-key-designer.

## Failures

Retry with backoff for transient errors; DLQ after N attempts; each DLQ has an owner, an alert, a runbook and a replay
tool. Distinguish poison messages (fix code, replay) from bad data (fix data, skip).

## Replay

Kafka retention/compaction or an event archive enables rebuilding read models and onboarding new consumers. Consumers must
handle replays idempotently; side effects (emails) need guards.

## Observability

Propagate W3C trace context in message headers; consumer lag per group; end-to-end latency (event time to processed);
flow dashboards per correlation ID; event catalogue showing producers and consumers.

## Testing

Contract tests for event schemas (consumer-driven or registry compatibility checks); component tests with embedded
brokers/Testcontainers; chaos tests for duplicate and out-of-order delivery.

## Sources

Martin Fowler, "What do you mean by Event-Driven?"; Gregor Hohpe and Bobby Woolf, *Enterprise Integration Patterns*;
Chris Richardson, *Microservices Patterns*; CloudEvents specification (CNCF).
