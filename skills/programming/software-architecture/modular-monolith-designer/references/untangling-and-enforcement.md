# Untangling and Enforcement

## Breaking a cycle (A -> B -> A)

| Technique | When |
|-----------|------|
| Dependency inversion | A needs something from B; define an interface in A, B implements it |
| Domain events | B reacts to A's change; A publishes, B subscribes (A no longer calls B) |
| Move code | The function in A that B uses really belongs to B (or to a new module) |
| Merge | A and B change together all the time: they're one module |
| Extract shared concept | Both need a small value type: move it to the kernel (Money, CustomerId) |

## Shrinking `common`/`shared`

A shared module with high afferent coupling and no abstractions sits in the zone of pain: every change ripples. Keep only
stable value types and technical helpers there; move business logic to the owning module; split by purpose
(`shared/money`, `shared/ids`) and allow those as public sub-packages (`--public money,ids`).

## Reading the metrics

| Metric | Healthy pattern |
|--------|-----------------|
| Instability I | Core domain modules low I (stable), edge modules (API, adapters, features) high I |
| Abstractness A | Stable modules hold interfaces others implement (higher A) |
| Distance D | Near 0 for most modules; high D with low A and low I = rigid, high D with high A and high I = unused abstractions |
| Ce per module | Watch modules depending on most others (orchestrators that should be thin) |

## CI rules

**Python (import-linter)**
```ini
[importlinter]
root_package = app
[importlinter:contract:modules]
name = Modules are independent
type = independence
modules = app.billing, app.orders, app.catalog
[importlinter:contract:public-api]
name = Only public APIs cross modules
type = forbidden
source_modules = app.orders, app.catalog
forbidden_modules = app.billing.domain, app.billing.infrastructure
```

**TypeScript (dependency-cruiser)**
```js
{ name: "no-deep-module-imports", severity: "error",
  from: { path: "^src/([^/]+)/" },
  to: { path: "^src/([^/]+)/(?!index\\.ts$|api/)", pathNot: "^src/$1/" } },
{ name: "no-circular", severity: "error", from: {}, to: { circular: true } }
```

**Java (Spring Modulith / ArchUnit)**
```java
@Test void verifyModules() { ApplicationModules.of(Application.class).verify(); }
// ArchUnit: slices().matching("com.acme.shop.(*)..").should().beFreeOfCycles()
```

**Go**: put internals in `billing/internal/...`; the compiler forbids imports from outside `billing/`.

**.NET**: one project per module with `internal` types; NetArchTest rules for cycles and layering.

Run `module_coupling.py --json` in CI as well to track metrics over time and fail on new cycles.
