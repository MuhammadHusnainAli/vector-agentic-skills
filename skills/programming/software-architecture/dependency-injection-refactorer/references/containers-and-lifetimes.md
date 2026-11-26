# Containers and Lifetimes

## Pure DI vs container

| | Pure DI (manual wiring) | Container |
|---|-------------------------|-----------|
| Fits | Small/medium apps, Go, libraries | Large graphs, frameworks built around one (Spring, ASP.NET, NestJS, Angular) |
| Pros | Compile-time safety, explicit | Less wiring code, lifetimes and scopes handled, interceptors |
| Cons | Wiring code grows | Runtime errors for missing registrations, magic |

Either way: one composition root, constructor injection, no container references in business code.

## Lifetimes

| Lifetime | Use for | Never inject into |
|----------|---------|-------------------|
| Singleton | Stateless, thread-safe services; HTTP clients; caches; config | (anything can depend on it) |
| Scoped | Per-request/unit of work: DB context/session, current user, transaction | Singletons (captive dependency) |
| Transient | Lightweight, stateful-per-use objects | Singletons if they hold per-request state |

Captive dependency: a singleton holding a scoped DbContext keeps one context for the app's life (stale data, concurrency
bugs). Fix: inject a factory (`IServiceScopeFactory`, `Provider<T>`, `ObjectFactory<T>`) and create a scope per
operation. ASP.NET Core's `ValidateScopes`/`ValidateOnBuild` catches this at startup in development.

## Runtime values

Values only known at runtime (tenant ID, file name) are method parameters or go through a factory
(`ReportGeneratorFactory.create(tenant)`), not container registrations.

## Framework notes

| Framework | Notes |
|-----------|-------|
| Spring | Constructor injection (no `@Autowired` fields); `@Configuration` as composition root; avoid `ApplicationContext.getBean` |
| ASP.NET Core | `builder.Services.Add*`; keyed services (.NET 8+); validate scopes |
| NestJS | Providers with tokens for interfaces; scope REQUEST sparingly (it bubbles up) |
| Angular | Hierarchical injectors; `inject()` function |
| Dagger/Hilt | Compile-time graph; scopes via components |
| Python | Explicit wiring, FastAPI `Depends`, `dependency-injector` for larger apps |
| Go | Explicit constructors in `main`; google/wire (codegen) or uber/fx for large graphs |

## Over-injection

More than ~5 constructor dependencies usually means several responsibilities: split the class, or group related
dependencies behind a facade service that has its own meaning (not a "dependency bag").

## Sources

Mark Seemann and Steven van Deursen, *Dependency Injection Principles, Practices, and Patterns*; Martin Fowler,
"Inversion of Control Containers and the Dependency Injection pattern"; Michael Feathers, *Working Effectively with
Legacy Code* (seams).
