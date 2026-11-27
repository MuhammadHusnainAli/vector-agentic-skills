---
name: hexagonal-architecture-refactorer
description: "Refactor code toward hexagonal architecture (ports and adapters) in safe, small steps: identifying driving adapters (HTTP controllers, CLI, consumers, schedulers) and driven adapters (databases, HTTP clients, queues, clocks, file systems), defining ports owned by the application core (use-case interfaces in, repository and gateway interfaces out), moving business rules out of controllers and ORM entities into the core, mapping between transport/persistence models and domain models, wiring with composition roots, testing the core with in-memory adapters, and examples in Java/Spring, TypeScript/NestJS, Python/FastAPI, Go and C#. Includes a step-by-step refactoring recipe that keeps tests green, and guidance on when hexagonal is overkill (CRUD apps). Reviews code for framework annotations in the domain, ORM entities leaking through APIs, ports shaped like the database, adapters containing business rules and anaemic use cases. Use when decoupling business logic from frameworks and infrastructure."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Hexagonal Architecture Refactorer

Hexagonal architecture (Alistair Cockburn) puts the application core at the centre and everything else outside: the web
framework, the database, the message broker, the clock. The core declares what it needs through ports. Adapters
implement those ports for a particular technology. The result is business logic you can test in milliseconds without a
database and change without touching HTTP code, and infrastructure you can swap. This skill refactors existing code
toward that shape one use case at a time, without a rewrite.

## Trigger Conditions

Activate this skill when the user:
- Wants to decouple business logic from a framework, ORM or external APIs
- Has fat controllers, logic in ORM entities, or tests that need a real database for every rule
- Asks about ports and adapters, or how to structure a service around use cases

Layer dependency checks: [clean-architecture-layer-reviewer](../clean-architecture-layer-reviewer/SKILL.md). Dependency injection: [dependency-injection-refactorer](../dependency-injection-refactorer/SKILL.md).
Domain modelling: [ddd-aggregate-designer](../ddd-aggregate-designer/SKILL.md).

## Shape

```
        driving side                     application core                      driven side
  HTTP controller ──calls──> [in port: PlaceOrder] ──> use case ──> [out port: OrderRepository] <──implements── PostgresOrderRepository
  Kafka consumer  ──calls──>                           domain model  [out port: PaymentGateway] <──implements── StripePaymentGateway
  CLI / scheduler                                                    [out port: Clock]          <──implements── SystemClock
```
Dependencies point inward: adapters depend on ports; the core depends on nothing outside itself.

## Workflow

```
1. INVENTORY -> list driving and driven adapters; find where business rules live today (references/refactoring-recipe.md)
2. PICK      -> one use case with real logic and painful tests
3. PORTS     -> in port (use case interface/command) and out ports shaped by the core's needs, not by tables or SDKs
4. MOVE      -> rules from controller/ORM into the use case and domain; map at the edges
5. ADAPT     -> wrap existing repositories/clients as adapters implementing the ports
6. WIRE      -> composition root (DI container or main) builds adapters and injects them
7. TEST      -> core tests with in-memory adapters; adapter tests against real infrastructure (Testcontainers)
8. REPEAT    -> next use case; delete dead paths
```

## When Not to Bother

| Situation | Better choice |
|-----------|---------------|
| CRUD with little logic | Framework defaults (active record, generated APIs) |
| Short-lived prototype | Speed over structure |
| Logic lives in SQL/reporting | Well-tested queries, not ports |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| HX001 | high | Core imports framework, ORM or SDK types |
| HX002 | high | Business rules in controllers, consumers or adapters |
| HX003 | medium | Out ports mirror tables or vendor APIs instead of the core's needs |
| HX004 | medium | ORM entities or HTTP DTOs used as domain objects across layers |
| HX005 | medium | Core can't be tested without infrastructure |
| HX006 | low | Port per method or interfaces with one implementation everywhere "just in case" |

## Output

Adapter inventory, target structure, ports per use case, step-by-step refactoring plan with tests, example code in the
user's stack, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [refactoring-recipe.md](references/refactoring-recipe.md) | Step-by-step recipe, before/after code, mapping, testing strategy, folder layouts per language |
| [ports-and-adapters-examples.md](references/ports-and-adapters-examples.md) | Ports and adapters in Java/Spring, TypeScript, Python, Go and C#; composition roots; sources |
