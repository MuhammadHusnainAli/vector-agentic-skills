---
name: ddd-aggregate-designer
description: "Design DDD aggregates that protect business invariants and stay small enough to perform under concurrency: finding true invariants (rules that must hold at every commit), Vernon's rules (protect invariants inside boundaries, design small aggregates, reference other aggregates by ID, update other aggregates with eventual consistency), entities vs value objects, aggregate roots as the only entry point, optimistic concurrency with versions, domain events from aggregates, repositories per aggregate, sizing against contention and load, and the Aggregate Design Canvas. Includes code in Java, C#, TypeScript and Python. Reviews models for large aggregates that lock everything, object graphs loaded through references, invariants enforced in services, multiple aggregates modified in one transaction, public setters and missing version checks. Use when modelling aggregates or fixing concurrency conflicts and bloated domain models."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# DDD Aggregate Designer

An aggregate is a consistency boundary: a cluster of objects changed together in one transaction so that a business rule
holds at every commit. Draw it too large (an Order containing the Customer, every Product and all Shipments) and every
change contends for the same lock and loads half the database. Draw it too small and the rule that "an order can't
exceed the customer's credit limit" lives in a service where nothing enforces it under concurrency. This skill finds the
real invariants and sizes aggregates around them.

## Trigger Conditions

Activate this skill when the user:
- Models entities and aggregates in a DDD codebase
- Has optimistic-lock conflicts, slow loads of large object graphs, or invariants broken under concurrency
- Asks how to split a large model or where a rule should live

Context boundaries: [ddd-bounded-context-mapper](../ddd-bounded-context-mapper/SKILL.md). Event-sourced aggregates: [cqrs-event-sourcing-designer](../cqrs-event-sourcing-designer/SKILL.md). Layering:
[clean-architecture-layer-reviewer](../clean-architecture-layer-reviewer/SKILL.md).

## Vernon's Rules

1. Model true invariants in consistency boundaries.
2. Design small aggregates (root + value objects, few entities).
3. Reference other aggregates by identity only.
4. Use eventual consistency (domain events) to update other aggregates.

## Workflow

```
1. RULES     -> list business rules; mark those that must hold at every commit (true invariants) (references/aggregate-design.md)
2. CLUSTER   -> group data each invariant needs; that's a candidate boundary
3. SHRINK    -> remove anything not needed by an invariant; references by ID
4. CHECK     -> contention: who updates this concurrently? how big does it get (collection growth)?
5. CROSS     -> rules spanning aggregates: eventual consistency via events, or a process/saga; or redraw
6. CODE      -> root methods enforcing invariants, value objects, version for optimistic concurrency, events (references/aggregate-code.md)
7. CANVAS    -> Aggregate Design Canvas: commands, invariants, events, size, throughput
```

## Sizing Checklist

| Question | Warning sign |
|----------|--------------|
| Does every child need to load to enforce a rule? | Lazy loading collections to check one field |
| Do many users update it at once? | Version conflicts on hot aggregates (a popular product's stock) |
| Can its collections grow unbounded? | Order with 100k lines, chat room with all messages |
| Do changes really need to be atomic? | "Must" rules that business accepts as eventually consistent |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| AG001 | high | Invariants enforced in application services instead of the aggregate |
| AG002 | high | Several aggregates modified in one transaction routinely |
| AG003 | high | No optimistic concurrency (version) on aggregates updated concurrently |
| AG004 | medium | Large aggregates with unbounded collections or object references to other aggregates |
| AG005 | medium | Public setters / children modified directly, bypassing the root |
| AG006 | low | Value concepts modelled as entities (or primitives) |

## Output

Invariant list, aggregate boundaries with rationale, cross-aggregate consistency approach, Aggregate Design Canvas per
aggregate, code skeletons, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [aggregate-design.md](references/aggregate-design.md) | Invariant discovery, boundary examples, contention, eventual consistency, canvas, sources |
| [aggregate-code.md](references/aggregate-code.md) | Root, value objects, events and versioning in Java, C#, TypeScript and Python; repository rules |
