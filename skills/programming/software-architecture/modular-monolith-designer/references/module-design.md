# Module Design

## Boundaries

Modules follow business capabilities (billing, ordering, catalogue), not technical layers (controllers, services,
repositories). A module contains its own layers. Use the same boundary heuristics as services
(microservices-boundary-designer): change coupling, data ownership, language.

## Public API

| Element | Example |
|---------|---------|
| Facade / application service | `BillingApi.createInvoice(cmd)` |
| DTOs / contracts | `InvoiceDto`, immutable, no ORM entities |
| Published events | `InvoiceIssued` with IDs and the data consumers need |
| Extension points | Interfaces other modules implement (`PaymentMethodProvider`) |

Everything else is internal. Language support: Java packages + Spring Modulith or ArchUnit; .NET `internal` +
assemblies; Go `internal/` directories (compiler-enforced); TS barrel files + dependency-cruiser; Python `_private`
naming + import-linter contracts.

## Data ownership

- One schema per module (`billing.invoices`, `orders.orders`); the module's code alone accesses it (enforce with DB roles
  where possible).
- No foreign keys across schemas; store IDs.
- Queries spanning modules: call the other module's API, or maintain a local read model updated from its events.
- Transactions across modules: prefer events with the outbox and eventual consistency. When a business rule genuinely
  needs atomicity across two modules, that's a signal the boundary is wrong.

## Communication

| Style | Use |
|-------|-----|
| Direct call to a facade | Queries and commands needing an immediate answer |
| In-process domain events (published after commit) | Reactions in other modules (send email after order placed) |
| Outbox + async handlers | Reactions that must survive crashes; same shape as future microservice messaging |

## Testing

Module tests run the module with its own schema and fakes for other modules' APIs; a small set of end-to-end tests covers
cross-module flows. Spring Modulith `@ApplicationModuleTest` bootstraps one module.

## Extraction readiness

A module is ready to become a service when: no cycles, only public API used by others, own schema with no cross-schema
joins, communication via events/facades that can become network calls, and a real reason to deploy or scale
separately (team, scale, compliance).

## Sources

Simon Brown, "Modular monoliths" (talks and C4 writings); Kamil Grzybek, Modular Monolith with DDD reference
implementation; Spring Modulith documentation; Robert C. Martin, *Clean Architecture* (component principles: ADP, SDP,
SAP and the I/A metrics).
