# Layer Responsibilities

| Concern | Layer | Notes |
|---------|-------|-------|
| Entities, value objects, invariants | Domain | No framework annotations if avoidable (pragmatic exception: JPA annotations in some teams, decided explicitly) |
| Domain events | Domain | Plain objects |
| Use cases / application services | Application | Orchestrate domain objects and ports; one per user intent |
| Ports (repository and gateway interfaces) | Application (or domain for repositories) | Owned by the layer that uses them |
| Input/output DTOs of use cases | Application | Plain data, no HTTP or ORM types |
| Transactions | Application (use case boundary) | Via a port/unit of work or framework annotation on the use case adapter |
| Input format validation (JSON shape, types) | Adapter | Request schemas (Pydantic, class-validator, Bean Validation) |
| Business validation (credit limit, state transitions) | Domain | Never only in the controller |
| Authorisation | Application (policy checks) + adapter (authentication) | |
| Mapping HTTP <-> use case DTOs | Adapter (controller/presenter) | |
| Mapping domain <-> ORM rows | Adapter (repository implementation) | |
| Error translation (domain error -> HTTP 409) | Adapter | Domain raises domain errors |
| Logging, metrics, tracing | Adapters and decorators | Domain logic stays free of logging frameworks; emit events or return results |
| Configuration, DI wiring | Main / composition root | |

## Crossing a boundary inward-out

When an inner layer needs something an outer layer provides (persistence, email, time), the inner layer defines an
interface and the outer layer implements it (dependency inversion). Data crossing the boundary is in the inner layer's
types.

## Variations

| Style | Difference |
|-------|-----------|
| Onion (Palermo) | Same rule; domain model, domain services, application services, infrastructure rings |
| Hexagonal (Cockburn) | Inside vs outside, ports and adapters; no prescribed inner rings |
| Classic N-tier | Presentation -> business -> data access; data layer at the bottom (dependencies point toward the database: the inversion is the key change) |
| Relaxed layering | Outer layers may skip inner ones (adapters read domain types directly): default in layer_rules.py; `--strict` forbids |
| Vertical slices | Organise by feature first; layering inside slices only where logic warrants it |

## Smells

- Domain classes with only getters/setters and all logic in services (anaemic model; fine for CRUD, not for rich domains)
- `utils`/`helpers` imported by every layer that contain business logic
- Interfaces with a single implementation everywhere "for testability" where a fake would suffice

## Sources

Robert C. Martin, *Clean Architecture* (2017); Jeffrey Palermo, "The Onion Architecture" (2008); Alistair Cockburn,
"Hexagonal Architecture"; Jimmy Bogard, "Vertical Slice Architecture".
