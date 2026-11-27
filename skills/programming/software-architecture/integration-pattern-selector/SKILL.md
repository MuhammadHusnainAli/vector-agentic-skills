---
name: integration-pattern-selector
description: "Choose how two or more systems should integrate, and design the integration so it survives failures and change: integration styles (file transfer, shared database, remote procedure invocation, messaging) and their modern forms (REST, gRPC, GraphQL, webhooks, events and streams, CDC, batch ETL/ELT, iPaaS), synchronous vs asynchronous by latency, coupling and availability needs, Enterprise Integration Patterns (message channel, router, translator, splitter, aggregator, content enricher, claim check, idempotent receiver, dead letter channel, process manager), data formats and contracts, error handling and replay, SaaS and partner integrations, and integration platforms. Includes a decision table and integration spec template. Reviews integrations for shared databases, needless sync chains, missing idempotency and point-to-point sprawl. Use when connecting systems, services, SaaS tools or partners."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Integration Pattern Selector

Most integration problems come from the wrong style, not bad code. Two teams sharing a database table can never change
their schema independently. A synchronous call for something that could happen in five minutes turns a partner's outage
into yours. Nightly CSV files feed a process that customers expect in real time. Hohpe and Woolf catalogued the
solutions in *Enterprise Integration Patterns*, and they still describe Kafka, webhooks and iPaaS flows today. This skill
picks the style per integration from its latency, coupling and reliability needs, applies the right patterns, and writes
the contract down.

## Trigger Conditions

Activate this skill when the user:
- Connects two systems, services, SaaS applications or partners
- Chooses between API calls, events, webhooks, CDC, files and ETL
- Has fragile integrations: cascading failures, lost messages, duplicated data, point-to-point sprawl

Event-driven design: [event-driven-architecture-designer](../event-driven-architecture-designer/SKILL.md). Webhooks: [webhook-receiver-builder](../../backend-apis/webhook-receiver-builder/SKILL.md). Third-party APIs:
[third-party-api-client-generator](../../backend-apis/third-party-api-client-generator/SKILL.md). Legacy migration: [strangler-fig-migration-planner](../strangler-fig-migration-planner/SKILL.md).

## Choosing the Style

| Need | Style | Example |
|------|-------|---------|
| Caller needs an answer now | Sync request/response (REST/gRPC) | Price quote at checkout |
| Notify others something happened | Events (pub/sub) | OrderPlaced to fulfilment, analytics, email |
| Hand off work to be done later, reliably | Message queue (point-to-point) | Generate invoice PDF |
| External system pushes changes to you | Webhooks (with verification and retries) | Payment provider status |
| Replicate data from a system you can't change | CDC | Legacy DB to new service |
| Large periodic data sets, analytics | Batch ELT/file transfer | Daily ledger export to the warehouse |
| Many SaaS apps, business-owned flows | iPaaS | CRM to marketing automation |
| Two apps sharing one database | Avoid (except within one team's service) | |

## Workflow

```
1. DESCRIBE  -> systems, owners, data, direction, volume, latency need, consistency need (references/integration-spec.md)
2. STYLE     -> table above; prefer async when the caller doesn't need the answer to proceed
3. PATTERNS  -> EIP building blocks: translator, router, enricher, claim check, idempotent receiver (references/eip-patterns.md)
4. CONTRACT  -> schema, versioning, SLAs, error semantics, ownership
5. FAILURE   -> retries with backoff, idempotency, DLQ with owner, replay, reconciliation
6. TOPOLOGY  -> avoid point-to-point sprawl: hub (broker/event bus) or platform where many systems integrate
7. OBSERVE   -> correlation IDs end to end, lag/latency, failure dashboards per integration
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| IP001 | high | Shared database as the integration between teams/systems |
| IP002 | high | No idempotency or dead-letter handling on at-least-once channels |
| IP003 | medium | Synchronous chains for work that could be asynchronous (availability multiplied down) |
| IP004 | medium | Undocumented or unversioned contracts |
| IP005 | medium | Point-to-point integrations growing as n(n-1)/2 |
| IP006 | low | No reconciliation for integrations that move money or inventory |

## Output

Integration inventory, style and patterns per integration with rationale, contracts, failure handling, topology and
observability, as integration specs.

## Additional Resources

| File | Content |
|------|---------|
| [eip-patterns.md](references/eip-patterns.md) | EIP catalogue mapped to modern tools, styles comparison, topology options, sources |
| [integration-spec.md](references/integration-spec.md) | Integration spec template, SaaS/partner checklist, error handling matrix, reconciliation |
