---
name: cqrs-event-sourcing-designer
description: "Decide whether CQRS and/or event sourcing fit, and design them so they stay operable for years: CQRS without event sourcing as the common case, event-sourced aggregates (decide/evolve functions, append with expected version), event store choice (EventStoreDB/Kurrent, Marten, Axon, DynamoDB or PostgreSQL tables), projections and read models with checkpoints, rebuilds and replays, snapshots, event schema evolution (upcasting, weak schema, versioned events, copy-and-transform), GDPR and crypto-shredding, eventual consistency in the UI, idempotent projections, testing with given-when-then, and operational concerns (projection lag, store growth). Reviews designs for event sourcing everywhere, CRUD events, events without versioning, read models queried for decisions, projections that can't be rebuilt, missing optimistic concurrency and personal data in immutable events. Use when designing CQRS, event sourcing or read models."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# CQRS and Event Sourcing Designer

CQRS separates the model that changes data from the models that read it. Event sourcing stores the changes themselves
(the events) as the source of truth and derives state from them. Together they give audit trails, temporal queries and
read models shaped exactly for each screen. They also bring eventual consistency, event versioning forever, projections
to operate, and personal data in an append-only log. This skill decides where they pay off (usually a few core
aggregates, rarely a whole system) and designs them to survive schema changes, replays and deletion requests.

## Trigger Conditions

Activate this skill when the user:
- Considers CQRS or event sourcing, or inherits an event-sourced system
- Designs read models/projections, event stores, snapshots or event versioning
- Needs audit history, temporal queries or rebuildable views

Aggregate boundaries: [ddd-aggregate-designer](../ddd-aggregate-designer/SKILL.md). Events between services: [event-driven-architecture-designer](../event-driven-architecture-designer/SKILL.md). Event
documentation: [domain-event-catalog-writer](../domain-event-catalog-writer/SKILL.md).

## When It Fits

| Use | Signals |
|-----|---------|
| CQRS only (separate read models from a normal DB) | Reads need very different shapes/scale than writes; complex screens over several aggregates |
| Event sourcing | Audit and "how did we get here" are business requirements (finance, ledgers, compliance); temporal queries; domain naturally event-shaped; need to derive new views from history |
| Neither | CRUD with simple rules; team new to both; strong consistency needed on every read |

## Event-Sourced Aggregate

```
decide(command, state) -> events          (business rules, no side effects)
evolve(state, event)   -> state           (pure, used for rehydration and projections)
append(stream "order-123", events, expectedVersion = n)   (optimistic concurrency)
```

## Workflow

```
1. FIT       -> where (which aggregates), why (audit, temporal, read scale) (references/event-sourcing-design.md)
2. EVENTS    -> business facts in past tense, enough data to evolve state, versioned
3. STORE     -> event store or DB tables; streams per aggregate; append with expected version
4. PROJECT   -> read models per use case; checkpoints; idempotent handlers; rebuild procedure (references/projections-and-operations.md)
5. EVOLVE    -> upcasters/versioned events; never edit stored events in place without a migration plan
6. PRIVACY   -> personal data outside events or crypto-shredding
7. OPERATE   -> projection lag, rebuild time, snapshots, store growth, monitoring
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| CE001 | high | Event sourcing applied system-wide without need |
| CE002 | high | No optimistic concurrency on append (lost updates) |
| CE003 | high | Personal data in immutable events with no erasure strategy |
| CE004 | medium | CRUD/"Updated" events without business meaning |
| CE005 | medium | No event versioning/upcasting strategy |
| CE006 | medium | Projections not idempotent or not rebuildable |
| CE007 | medium | Commands validated against eventually consistent read models for invariants |

## Output

Fit decision per area, event list and schemas, store and stream design, projections with rebuild plan, versioning and
privacy strategy, tests and operations runbook.

## Additional Resources

| File | Content |
|------|---------|
| [event-sourcing-design.md](references/event-sourcing-design.md) | Decide/evolve code, stores, streams, snapshots, versioning, privacy, testing, sources |
| [projections-and-operations.md](references/projections-and-operations.md) | Projections, checkpoints, rebuilds, consistency in UIs, lag monitoring, PostgreSQL event store schema |
