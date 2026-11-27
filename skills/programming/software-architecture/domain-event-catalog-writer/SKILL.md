---
name: domain-event-catalog-writer
description: "Write and maintain a catalogue of domain and integration events that teams can discover, trust and evolve: per-event documentation (meaning, trigger, producer, consumers, payload schema, examples, ordering key, delivery guarantees, versioning and deprecation), naming conventions, ownership, AsyncAPI specifications for channels and messages, CloudEvents envelopes, schema registry links, generated catalogue sites (EventCatalog, Backstage, AsyncAPI Studio), consumer registration, change management with compatibility checks in CI, and documenting flows across events. Includes an event entry template, AsyncAPI example and governance checklist. Reviews catalogues for events without owners, undocumented consumers, schema in prose only, breaking changes without new versions, CRUD-shaped event names and stale documentation. Use when documenting events, setting up an event catalogue or governing event changes."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Domain Event Catalogue Writer

In an event-driven system the events are the API, yet they're usually the least documented part. Teams don't know an
`OrderPlaced` event already exists and publish their own `OrderCreated`. Producers change a field and break three
consumers they didn't know about. Nobody can say what happens after a payment fails. A catalogue fixes this: one place
listing every event with its meaning, owner, schema, consumers and version history, generated from machine-readable specs
so it stays true.

## Trigger Conditions

Activate this skill when the user:
- Documents events or sets up an event catalogue
- Writes AsyncAPI specs or schema registry conventions
- Needs governance for event changes and consumer impact

Event design: [event-driven-architecture-designer](../event-driven-architecture-designer/SKILL.md). Discovering events: [event-storming-facilitator](../event-storming-facilitator/SKILL.md). Event-sourced
events: [cqrs-event-sourcing-designer](../cqrs-event-sourcing-designer/SKILL.md).

## Event Entry Template

```markdown
## OrderPlaced (v2)                                   owner: Checkout team (#team-checkout)
**Meaning:** A customer committed to buy; payment authorisation is pending. Not emitted for draft or quote orders.
**Trigger:** POST /orders succeeds, or a quote is accepted.
**Channel:** kafka `orders.order-placed.v2` (key: orderId)   **Delivery:** at-least-once, ordered per orderId
**Schema:** schemas/orders/order-placed.v2.avsc (registry subject orders.order-placed-value, compatibility BACKWARD)
**Example:** {"orderId":"ord_123","customerId":"cus_9","total":{"amount":"59.90","currency":"EUR"},"lines":[...],"placedAt":"..."}
**Consumers:** Payments (authorise), Fulfilment (reserve stock), Analytics (funnel), Notifications (confirmation email)
**Related:** precedes PaymentAuthorised | PaymentFailed; followed by OrderConfirmed
**Versions:** v1 deprecated 2026-09-01 (removal 2027-03-01): total was a float
```

## Workflow

```
1. INVENTORY -> collect events from code, broker topics, registry subjects and EventStorming (references/catalogue-structure.md)
2. NORMALISE -> naming (past tense, domain language), owners, one meaning per event
3. SPECIFY   -> AsyncAPI per service; schemas in a registry; CloudEvents envelope
4. GENERATE  -> catalogue site from specs (EventCatalog, Backstage, AsyncAPI generator)
5. CONSUMERS -> register consumers (spec, catalogue, or registry ACLs) so impact is known
6. GOVERN    -> compatibility checks in CI, deprecation policy, review for new events (references/asyncapi-and-governance.md)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| EC001 | high | Breaking schema change without a new version and migration window |
| EC002 | medium | Events without an owner or meaning statement |
| EC003 | medium | Consumers unknown to producers |
| EC004 | medium | Schemas only described in prose (no machine-readable schema) |
| EC005 | low | CRUD/technical names (OrderTableUpdated) or duplicate events with different names |
| EC006 | low | Catalogue maintained by hand and out of date |

## Output

Catalogue entries, AsyncAPI documents, naming and versioning conventions, consumer registry, governance process and CI
checks.

## Additional Resources

| File | Content |
|------|---------|
| [catalogue-structure.md](references/catalogue-structure.md) | Inventory, naming conventions, catalogue layout, flows, tooling comparison |
| [asyncapi-and-governance.md](references/asyncapi-and-governance.md) | AsyncAPI 3 example, schema registry setup, compatibility CI, deprecation policy, sources |
