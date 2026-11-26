# Catalogue Structure

## Inventory sources

| Source | How |
|--------|-----|
| Code | Grep for publish calls / event classes |
| Broker | List topics/exchanges/queues and their producers/consumers (ACLs, consumer groups) |
| Schema registry | List subjects and versions |
| EventStorming boards | Business events not yet implemented |
| Tracing | Message spans showing producers and consumers |

## Naming conventions

- Event type: `<Entity><PastTenseVerb>` in the context's language: `OrderPlaced`, `InvoiceIssued`, `ClaimRejected`.
- Topic/channel: `<context>.<event-kebab>.v<major>` (e.g. `orders.order-placed.v2`) or one topic per aggregate stream with
  a `type` field, decided once per organisation.
- CloudEvents `type`: reverse-DNS `com.acme.orders.order-placed.v2`.

## Layout

```
events/
  orders/
    order-placed.md            (entry, generated or hand-written meaning + generated schema section)
    order-cancelled.md
  payments/
  flows/
    checkout.md                (sequence of events across services with a diagram)
asyncapi/
  orders.yaml
  payments.yaml
```

## Flows

Document cross-service flows as sequences of events (Mermaid sequence diagrams or EventCatalog flows): who reacts, what
they emit, timeouts and compensations. These answer "what happens after X?".

## Tooling

| Tool | Strength |
|------|----------|
| EventCatalog | Docs site for domains, services, events, flows; plugins for AsyncAPI/OpenAPI/registries |
| AsyncAPI Studio + generator | Spec editing and HTML/Markdown docs |
| Backstage (AsyncAPI plugin, API entity) | Organisation-wide catalogue with ownership |
| Confluent Stream Catalog / Apicurio | Registry-centric metadata and lineage |
