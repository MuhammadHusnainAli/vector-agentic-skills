---
name: microservices-boundary-designer
description: "Draw microservice boundaries that let teams ship independently instead of creating a distributed monolith: boundaries from business capabilities and bounded contexts rather than entities or layers, data ownership (one writer per data set), coupling analysis (change coupling from git history, call graphs, shared tables), cohesion and team alignment with Conway's law and Team Topologies, granularity forces (disintegrators vs integrators from Ford and Richards), synchronous vs asynchronous contracts between services, handling cross-boundary queries and transactions, and a scorecard for candidate services. Reviews designs for entity services (OrderService, CustomerService calling each other on every request), shared databases, chatty call chains, services that always deploy together, nano-services and boundaries that cut across a team. Use when splitting a system into services, reviewing proposed boundaries or fixing services that can't deploy independently."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Microservices Boundary Designer

The value of microservices is independent change: a team ships its service without coordinating a release with five
others. Bad boundaries destroy that and keep all the costs. An entity-per-service split (Customer, Order, Product)
means every feature touches three services and every request fans out across the network. Two services sharing a table
are one service with two deploy pipelines. This skill draws boundaries around business capabilities and data ownership,
tests them against change history and team structure, and sizes services using explicit granularity forces.

## Trigger Conditions

Activate this skill when the user:
- Splits a system into microservices or reviews proposed service boundaries
- Has services that must deploy together, chatty synchronous chains or shared databases
- Asks how big a microservice should be, or whether to merge or split services

Incremental extraction from a monolith: [monolith-to-microservices-planner](../monolith-to-microservices-planner/SKILL.md). Staying in one deployable:
[modular-monolith-designer](../modular-monolith-designer/SKILL.md). Context mapping: [ddd-bounded-context-mapper](../ddd-bounded-context-mapper/SKILL.md).

## Workflow

```
1. CAPABILITIES -> list business capabilities and their language (references/boundary-heuristics.md)
2. CONTEXTS     -> group into bounded contexts; one model and one owning team each
3. DATA         -> assign every table/entity to exactly one owner; others get copies via events or APIs
4. EVIDENCE     -> change coupling (files changed together), runtime calls, shared tables; adjust boundaries
5. GRANULARITY  -> weigh disintegrators vs integrators; merge nano-services, split hot spots
6. CONTRACTS    -> events for state changes others react to; sync APIs only for queries that need fresh data
7. SCORE        -> candidate scorecard; decide; record in an ADR (references/boundary-scorecard.md)
```

## Granularity Forces

| Split when (disintegrators) | Keep together when (integrators) |
|-----------------------------|----------------------------------|
| Different rates of change | Need for ACID transactions across the data |
| Different scalability or availability needs | Workflows with heavy back-and-forth calls |
| Different security/compliance scope (PCI, PII) | Shared domain logic that would be duplicated |
| Different owning teams | Data relationships queried together constantly |
| Fault isolation required | No team to own the extra service |
| Different technology needs | Latency budget can't absorb network hops |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| MB001 | high | Shared database tables written by more than one service |
| MB002 | high | Services that always change and deploy together (distributed monolith) |
| MB003 | high | Entity services: a typical request calls 3+ services synchronously in a chain |
| MB004 | medium | Boundary splits one team's work, or one service is owned by several teams |
| MB005 | medium | Distributed transactions (2PC) across services instead of sagas or a merged boundary |
| MB006 | medium | Nano-services with no independent reason to change |
| MB007 | low | No explicit contracts or versioning between services |

## Output

Capability map, proposed services with owned data and team, coupling evidence, granularity decisions, contracts between
services, scorecard and ADR.

## Additional Resources

| File | Content |
|------|---------|
| [boundary-heuristics.md](references/boundary-heuristics.md) | Capabilities, bounded contexts, data ownership, change coupling from git, cross-boundary queries and transactions |
| [boundary-scorecard.md](references/boundary-scorecard.md) | Candidate scorecard, worked example, warning signs, sources |
