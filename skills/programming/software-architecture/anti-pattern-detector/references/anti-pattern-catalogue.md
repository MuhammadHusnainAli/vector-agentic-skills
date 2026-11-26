# Anti-Pattern Catalogue

## Code level

| Anti-pattern | Signals | Refactoring | Not a problem when |
|--------------|---------|-------------|--------------------|
| God class | > 500-1,000 lines, many unrelated methods, high fan-in and fan-out, hotspot | Extract class by responsibility; move methods to data owners | Generated code, stable legacy nobody changes |
| Long function | > 50-80 lines, deep nesting, many branches | Extract function, guard clauses, decompose conditional | Linear setup code, tables |
| Shotgun surgery | Small feature touches many files (change coupling) | Move related behaviour together | Cross-cutting rename |
| Feature envy | Method uses another object's data more than its own | Move method | DTO mappers |
| Primitive obsession | `float price`, `str email`, `(lat, lon)` tuples everywhere | Value objects (Money, Email, GeoPoint) | Boundaries/serialisation |
| Long parameter list | 5+ params, booleans among them | Parameter object, builder, split function | |
| Boolean flag argument | `render(true, false)` | Two functions or an enum | |
| Temporal coupling | Methods must be called in an order (`init()` then `run()`) | Constructor establishes invariants, builder, types per state | |
| Duplicated logic | Same rule in several places, diverging | Extract and share in the owning module | Coincidental similarity (different reasons to change) |
| Anaemic domain model | Entities with only getters/setters, rules in services | Move invariants into entities/value objects | CRUD apps without rules |

## Design level

| Anti-pattern | Signals | Refactoring |
|--------------|---------|-------------|
| Singleton abuse | `getInstance()` calls everywhere, test order dependence | Dependency injection |
| Service locator | `container.resolve` inside classes | Constructor injection |
| Inheritance for reuse | Base classes with unrelated helpers, deep trees, overrides that throw | Composition, delegation |
| Leaky abstraction | Callers catch vendor exceptions, know about SQL | Ports with domain types and errors |
| Golden hammer | Same tool for every problem (everything in Redis, everything a microservice) | Choose per problem with criteria |
| Speculative generality | Interfaces and hooks with one use | Inline, YAGNI |
| Magic numbers/strings | Literals with meaning repeated | Named constants, enums |

## Architecture level

| Anti-pattern | Signals | Refactoring |
|--------------|---------|-------------|
| Big ball of mud | Cycles, no clear modules, everything imports everything | Modularise: boundaries, public APIs, break cycles |
| Distributed monolith | Lockstep deploys, shared DB, sync chains | Merge services or fix boundaries and data ownership |
| Shared database integration | Several apps writing the same tables | Owning service + API/events |
| Chatty services | Many calls per user request, N+1 over the network | Coarser APIs, local read models, merge |
| God service / orchestrator | One service everything calls, all logic | Push logic to owners; split by capability |
| Lava flow | Dead code and abandoned paths nobody dares delete | Usage telemetry, delete with flags |
| Accidental lock-in | Vendor SDK types throughout the domain | Adapters at edges (accept deliberate lock-in where valuable) |
| Architecture by résumé | Tech chosen for novelty | ADRs with criteria |
