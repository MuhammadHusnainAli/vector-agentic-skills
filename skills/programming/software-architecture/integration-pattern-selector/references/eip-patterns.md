# EIP Patterns

## The four styles (Hohpe and Woolf)

| Style | Coupling | Timeliness | Notes |
|-------|----------|------------|-------|
| File transfer | Low (format only) | Batch | Simple, robust, stale |
| Shared database | Very high (schema) | Immediate | Fast to build, blocks independent change |
| Remote procedure invocation | High (availability, interface) | Immediate | Easy to reason about; failure propagates |
| Messaging | Low (format, channel) | Near real time | Decoupled in time; needs idempotency and ops |

## Patterns and modern equivalents

| Pattern | Purpose | Modern tools |
|---------|---------|--------------|
| Message channel (point-to-point / pub-sub) | Transport | SQS, RabbitMQ queues, Kafka topics, SNS, EventBridge |
| Message router / content-based router | Send messages to the right destination | EventBridge rules, RabbitMQ exchanges, Kafka Streams branching, Camel |
| Message translator | Convert formats/models | Lambda/functions, Kafka Connect SMTs, ACL code |
| Content enricher | Add data from another source | Stream processing joins, enrichment functions |
| Content filter | Remove data consumers shouldn't see | PII stripping before publishing |
| Splitter / aggregator | Break up and recombine | Step Functions Map, Kafka Streams, batch jobs |
| Claim check | Store large payloads, pass a reference | S3 + message with key |
| Idempotent receiver | Process duplicates once | Processed-message table, idempotency keys |
| Dead letter channel | Park failed messages | DLQs with redrive |
| Guaranteed delivery | Persist until delivered | Durable queues, outbox |
| Process manager | Coordinate multi-step flows | Step Functions, Temporal, Camunda |
| Message store / replay | Re-process history | Kafka retention, EventBridge archive |
| Channel adapter | Connect apps to channels | Kafka Connect, Debezium, iPaaS connectors |
| Normalizer / canonical data model | Common format across many systems | Use sparingly; per-domain published languages age better |

## Topology

| Topology | Fits | Risk |
|----------|------|------|
| Point-to-point | 2-3 systems | Explodes combinatorially |
| Hub-and-spoke broker/bus | Many systems, events | Bus becomes a dumping ground without ownership |
| Event streaming platform | High volume, replay, many consumers | Operational investment |
| iPaaS | SaaS-heavy, business-owned automations | Logic hidden in a vendor tool; governance |

## Sources

Gregor Hohpe and Bobby Woolf, *Enterprise Integration Patterns* (2003) and enterpriseintegrationpatterns.com; Apache Camel
EIP documentation; Martin Kleppmann, *Designing Data-Intensive Applications*, ch. 11.
