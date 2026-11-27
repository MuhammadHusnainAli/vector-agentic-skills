---
name: design-pattern-selector
description: "Pick the right design pattern for a concrete problem, or none, by starting from the force that hurts (variation in behaviour, object creation, incompatible interfaces, cross-cutting concerns, state-dependent behaviour, notification, complex construction) instead of from a pattern catalogue. Covers the GoF creational, structural and behavioural patterns, enterprise patterns (repository, unit of work, specification, service layer), resilience and concurrency patterns, and their modern idioms (functions instead of strategies, closures instead of commands, language features like sealed types, pattern matching, decorators and generics), with a problem-to-pattern decision table, cost of each pattern, and the simplest alternative to try first. Reviews code for pattern-itis, singletons as global state and duplicated conditionals that need a pattern. Use when deciding how to structure a piece of code or reviewing pattern use."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Design Pattern Selector

Patterns are names for solutions to recurring forces. Applied without the force, they're just indirection: a
`PaymentStrategyFactoryProvider` for one payment method. Missing where the force is real, the code grows switch
statements duplicated in eight places. This skill starts from the symptom in the code, identifies the force, considers
the simplest fix first (often a function, a map or a language feature), and recommends a pattern only when it pays for
its indirection.

## Trigger Conditions

Activate this skill when the user:
- Asks which design pattern fits a problem, or whether a pattern is overkill
- Has duplicated conditionals, rigid object creation, tangled cross-cutting concerns or hard-to-extend code
- Reviews code for pattern misuse

Implementation of a chosen pattern: [gof-pattern-implementer](../gof-pattern-implementer/SKILL.md), [strategy-pattern-refactorer](../strategy-pattern-refactorer/SKILL.md),
[observer-pattern-implementer](../observer-pattern-implementer/SKILL.md), [dependency-injection-refactorer](../dependency-injection-refactorer/SKILL.md). Smells: [anti-pattern-detector](../anti-pattern-detector/SKILL.md).

## From Symptom to Pattern

| Symptom in the code | Force | Try first | Pattern when it pays |
|---------------------|-------|-----------|----------------------|
| Same `switch(type)` in many places | Behaviour varies by type | Polymorphism / sealed type + exhaustive match | Strategy, State |
| Algorithm chosen at runtime by config | Interchangeable behaviour | Map of functions | Strategy |
| Object behaviour changes with its status, with transition rules | State-dependent behaviour | Enum + transition table | State |
| Many constructor parameters, optional parts | Complex construction | Named/default args, data classes | Builder |
| Which class to instantiate depends on input/config | Creation varies | Factory function | Factory Method, Abstract Factory |
| Need to add logging/caching/retry around calls | Cross-cutting behaviour | Function decorator/middleware | Decorator, Proxy |
| Third-party API doesn't fit your interface | Interface mismatch | Thin wrapper function | Adapter |
| Complex subsystem used from many places | Too much surface | Module with a few functions | Facade |
| Others must react when something changes | Notification | Direct call if one known receiver | Observer / domain events |
| Undo, queueing or logging of operations | Operations as data | Closures/records | Command |
| Tree structures treated uniformly | Part-whole | Recursive data type | Composite |
| New operations over a stable type hierarchy | Double dispatch | Pattern matching | Visitor |
| Steps fixed, some vary | Algorithm skeleton | Higher-order function | Template Method |
| Pipeline of handlers that may stop processing | Chained handling | List of functions | Chain of Responsibility, middleware |

## Workflow

```
1. SYMPTOM   -> concrete code smell and the change that is painful today
2. FORCE     -> which variation or coupling causes it (table above)
3. SIMPLEST  -> language feature or function first; measure against upcoming changes
4. PATTERN   -> if still needed: pattern, its cost, and how it changes the next 3 likely changes (references/pattern-catalogue.md)
5. FIT       -> idiom for the language (references/modern-idioms.md)
6. REVIEW    -> check for pattern-itis and misapplication (review codes)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| DP001 | medium | Pattern without the force: one implementation, no variation expected |
| DP002 | medium | Singleton used as mutable global state |
| DP003 | medium | Duplicated type switches where polymorphism/strategy is warranted |
| DP004 | medium | Observer/event chains hiding control flow with no tracing |
| DP005 | low | Class-heavy pattern where a function or language feature suffices |
| DP006 | low | Pattern named in class names but implemented incorrectly (Factory that also configures and caches) |

## Output

Diagnosis (symptom, force), recommendation with the simplest viable option, pattern sketch in the user's language,
trade-offs, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [pattern-catalogue.md](references/pattern-catalogue.md) | GoF and enterprise patterns: intent, when to use, cost, common misuse, related patterns |
| [modern-idioms.md](references/modern-idioms.md) | Pattern equivalents in Python, TypeScript, Java 21, C#, Go, Kotlin and Rust; sources |
