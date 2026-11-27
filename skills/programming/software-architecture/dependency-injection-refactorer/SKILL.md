---
name: dependency-injection-refactorer
description: "Refactor code to use dependency injection so it becomes testable and its dependencies visible: finding hidden dependencies (new inside methods, static calls, singletons, module-level clients, direct clock/random/env access), constructor injection as the default, composition roots, pure DI vs containers (Spring, .NET DI, NestJS, Dagger/Hilt, InversifyJS, dependency-injector, FastAPI Depends, Go wire/fx), lifetimes (singleton, scoped, transient) and captive dependency bugs, factories for runtime values, avoiding the service locator, and incremental refactoring of legacy code with seams. Examples in Java, C#, TypeScript, Python and Go. Reviews code for service locators, constructor over-injection (a sign of too many responsibilities), scoped services captured by singletons, containers leaking into the domain and tests that need the container. Use when making code testable or introducing or cleaning up a DI container."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Dependency Injection Refactorer

Dependency injection means a class receives what it needs instead of fetching it. That makes dependencies visible in the
constructor, swappable in tests, and configured in one place. Containers are optional: they're a convenience for wiring,
not the point. Misused, they add their own problems: service locators that hide dependencies again, scoped database
contexts captured by singletons, and twelve-parameter constructors that hide a class doing too much. This skill
refactors legacy code toward constructor injection in small steps and sets up wiring that stays understandable.

## Trigger Conditions

Activate this skill when the user:
- Can't unit test code because it creates its own clients, reads globals or calls static methods
- Introduces a DI container or cleans one up
- Has lifetime bugs (stale DbContext, cross-request state), or service-locator code

Ports and adapters structure: [hexagonal-architecture-refactorer](../hexagonal-architecture-refactorer/SKILL.md). Strategies chosen via DI: [strategy-pattern-refactorer](../strategy-pattern-refactorer/SKILL.md).

## Hidden Dependencies to Find

| Smell | Example | Inject instead |
|-------|---------|----------------|
| Construction inside logic | `new SmtpClient()`, `requests.Session()` in a method | Interface/client via constructor |
| Static/global access | `DateTime.Now`, `time.time()`, `Math.random()`, `os.environ` | Clock, RandomSource, Settings object |
| Singletons | `Config.getInstance()` | Container singleton passed in |
| Module-level clients | `db = create_engine(...)` imported everywhere | Built in composition root, passed down |
| Service locator | `container.resolve(IMailer)` inside a class | Constructor parameter |

## Workflow

```
1. FIND      -> hidden dependencies (table above) in the code under change (references/refactoring-legacy.md)
2. SEAM      -> extract interface or function type for each; keep a default to avoid breaking callers
3. INJECT    -> constructor injection; parameter objects only for genuinely related settings
4. ROOT      -> build the object graph in one composition root (main/startup)
5. LIFETIMES -> singleton (stateless, thread-safe), scoped (per request/unit of work), transient (cheap, stateful) (references/containers-and-lifetimes.md)
6. TEST      -> unit tests construct objects directly with fakes; no container in unit tests
7. REVIEW    -> over-injection, captive dependencies, locators
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| DI001 | high | Scoped/transient dependency captured by a singleton (captive dependency) |
| DI002 | medium | Service locator calls inside business code |
| DI003 | medium | Hidden dependencies on time, randomness, environment or global clients |
| DI004 | medium | Constructor with 6+ dependencies (split responsibilities) |
| DI005 | low | Container types or annotations in domain code |
| DI006 | low | Unit tests that bootstrap the whole container |

## Output

Hidden dependency inventory, refactoring steps with seams, composition root, lifetime assignments, test examples and
review findings.

## Additional Resources

| File | Content |
|------|---------|
| [refactoring-legacy.md](references/refactoring-legacy.md) | Step-by-step refactoring with seams, clocks and config, before/after in Python, TypeScript, Java |
| [containers-and-lifetimes.md](references/containers-and-lifetimes.md) | Pure DI vs containers, lifetimes and captive dependencies, factories, per-framework setup, sources |
