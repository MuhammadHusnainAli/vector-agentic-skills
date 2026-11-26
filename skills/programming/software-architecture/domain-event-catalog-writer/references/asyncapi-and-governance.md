# AsyncAPI and Governance

## AsyncAPI 3.0 example

```yaml
asyncapi: 3.0.0
info: { title: Orders events, version: 2.1.0, contact: { name: Checkout team } }
servers:
  production: { host: kafka.internal:9092, protocol: kafka }
channels:
  orderPlaced:
    address: orders.order-placed.v2
    messages:
      OrderPlaced: { $ref: '#/components/messages/OrderPlaced' }
operations:
  publishOrderPlaced:
    action: send
    channel: { $ref: '#/channels/orderPlaced' }
components:
  messages:
    OrderPlaced:
      name: OrderPlaced
      contentType: application/json
      bindings: { kafka: { key: { type: string, description: orderId } } }
      payload:
        type: object
        required: [orderId, customerId, total, placedAt]
        properties:
          orderId: { type: string }
          customerId: { type: string }
          total: { type: object, properties: { amount: { type: string }, currency: { type: string } } }
          placedAt: { type: string, format: date-time }
      examples:
        - payload: { orderId: ord_123, customerId: cus_9, total: { amount: "59.90", currency: EUR }, placedAt: "2026-11-27T10:15:00Z" }
```

## Schema registry

- Subject per event type; compatibility BACKWARD (consumers on the new schema can read old data) or FULL for shared
  topics.
- Producers register schemas in CI, not at runtime in production.

## CI checks

- AsyncAPI lint (Spectral with AsyncAPI ruleset): owner, descriptions, examples present.
- Schema compatibility check against the registry for every change (`kafka-schema-registry-maven-plugin`, `buf breaking`
  for protobuf, JSON Schema diff tools).
- Fail on removed/renamed fields or type changes without a new major version.

## Deprecation policy

1. Publish v2 alongside v1; announce with removal date (e.g. 6 months).
2. Track consumers still on v1 (consumer groups/registry).
3. Remove v1 after all consumers migrate or the date passes with sign-off.

## Review for new events

Checklist: name in domain language, owner, meaning statement, schema, example, key/ordering, consumers expected, no
duplicate of an existing event.

## Sources

AsyncAPI 3.0 specification; CloudEvents specification; Confluent Schema Registry documentation (compatibility types);
EventCatalog documentation.
