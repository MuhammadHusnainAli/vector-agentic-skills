# Event Design

## Domain vs integration events

| | Domain event | Integration event |
|---|--------------|-------------------|
| Scope | Inside a bounded context/module | Between contexts/services |
| Shape | Rich, can change freely | Public contract, versioned, stable |
| Transport | In-process or local | Broker |

Translate domain events into integration events at the boundary; never publish internal models.

## Naming

Past-tense facts in the publisher's language: `OrderPlaced`, `PaymentCaptured`, `ShipmentDispatched`. Avoid commands
(`SendInvoice`) and CRUD noise (`OrderUpdated` with a diff of every column) unless consumers really need state sync.

## Envelope (CloudEvents-compatible)

```json
{
  "specversion": "1.0",
  "id": "01JDA6Q4M3F9W2...",
  "source": "/orders",
  "type": "com.acme.orders.order-placed.v1",
  "time": "2026-11-27T10:15:00Z",
  "subject": "order/ord_123",
  "datacontenttype": "application/json",
  "correlationid": "req_8f2...",
  "causationid": "01JDA6Q3...",
  "data": { "orderId": "ord_123", "customerId": "cus_9", "total": {"amount": "59.90", "currency": "EUR"}, "lines": [...] }
}
```
`id` for deduplication, `correlationid` to trace a business flow, `causationid` for the event/command that caused this one.

## Payload size

Thin events (IDs only) force consumers to call back (runtime coupling, load spikes). Carry the data most consumers need,
within reason (< 64 KB typical; large blobs by reference/claim check).

## Schema evolution

- Additive changes only within a version (new optional fields); consumers ignore unknown fields.
- Breaking change: new event type/version (`order-placed.v2`), publish both during migration.
- Schema registry (Confluent, Apicurio, Glue) with compatibility mode BACKWARD or FULL; Avro/Protobuf/JSON Schema.

## Choreography vs orchestration

| | Choreography | Orchestration |
|---|--------------|---------------|
| Control | Each service reacts to events | A coordinator tells services what to do |
| Good for | Simple fan-out reactions, few steps | Multi-step processes with compensation, timeouts, visibility |
| Risk | Implicit flow, hard to change and trace | Coordinator becomes a bottleneck or a god service |
| Tools | Broker topics | Step Functions, Temporal, Camunda, saga orchestrators |

Rule of thumb: more than 3-4 steps, compensation, or deadlines -> orchestrate.
