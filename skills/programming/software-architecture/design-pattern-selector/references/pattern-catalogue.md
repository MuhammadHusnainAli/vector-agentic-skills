# Pattern Catalogue

## Creational

| Pattern | Intent | Use when | Cost / misuse |
|---------|--------|----------|---------------|
| Factory Method | Subclasses/functions decide which object to create | Creation varies by input/config | Factories for classes with one implementation |
| Abstract Factory | Create families of related objects | Swappable families (UI themes, cloud providers) | Rarely needed outside frameworks |
| Builder | Step-by-step construction | Many optional parts, immutable result, validation at build | Use named args/data classes when the language has them |
| Prototype | Clone existing objects | Costly setup, many similar objects | Deep vs shallow copy bugs |
| Singleton | One instance | Truly unique resource managed by the container | Global mutable state, hidden dependencies, test pain; prefer DI scope |

## Structural

| Pattern | Intent | Use when | Cost / misuse |
|---------|--------|----------|---------------|
| Adapter | Convert an interface | Integrate third-party/legacy APIs behind your port | Leaking adaptee types |
| Decorator | Add behaviour by wrapping | Cross-cutting: caching, retry, metrics | Deep stacks hard to debug; order matters |
| Proxy | Control access | Lazy loading, remote access, authorisation | Hidden network calls |
| Facade | Simple interface to a subsystem | Many callers need a few operations | Becomes a god object |
| Composite | Treat parts and wholes uniformly | Trees (menus, expressions, org charts) | Forcing leaf-only operations onto composites |
| Bridge | Separate abstraction from implementation | Two dimensions varying independently | Overkill for one dimension |
| Flyweight | Share intrinsic state | Huge numbers of similar objects | Complexity; profile first |

## Behavioural

| Pattern | Intent | Use when | Cost / misuse |
|---------|--------|----------|---------------|
| Strategy | Interchangeable algorithms | Runtime choice, many variants, testing variants | Strategy per if/else |
| State | Behaviour by state, explicit transitions | Workflows with rules per state | State explosion; a table may be clearer |
| Observer | Notify dependents | Decoupled reactions | Memory leaks, hidden flow, ordering assumptions |
| Command | Requests as objects | Undo, queues, audit, retries | Ceremony for simple calls |
| Chain of Responsibility | Pass along handlers | Middleware, validation pipelines | Unclear which handler acted |
| Template Method | Skeleton with hooks | Fixed algorithm, varying steps | Inheritance coupling; prefer composition |
| Visitor | Operations over a type hierarchy | Many operations, stable types (ASTs) | Painful when types change; use pattern matching |
| Mediator | Centralise interactions | Many-to-many component chatter | God mediator |
| Memento | Capture/restore state | Undo, snapshots | Memory, encapsulation |
| Iterator | Sequential access | Custom collections | Built into languages |
| Interpreter | Evaluate a grammar | Small DSLs | Use a parser generator for anything real |

## Enterprise (Fowler, PoEAA)

| Pattern | Use when |
|---------|----------|
| Repository | Domain needs collection-like access to aggregates, persistence hidden |
| Unit of Work | Track changes and commit them together (ORMs implement it) |
| Specification | Composable business rules/queries |
| Service Layer | Application boundary coordinating use cases |
| Data Mapper vs Active Record | Rich domain vs simple CRUD |
| Value Object | Immutable concepts compared by value (Money, Email) |

## Resilience (Nygard)

Circuit breaker, bulkhead, timeout, retry with backoff, fallback, rate limiter: see retry-backoff-policy-designer and
api-rate-limit-handler-writer.
