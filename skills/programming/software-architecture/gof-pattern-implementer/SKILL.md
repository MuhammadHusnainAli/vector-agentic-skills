---
name: gof-pattern-implementer
description: "Implement Gang of Four design patterns correctly and idiomatically in Python, TypeScript, Java, C#, Go, Kotlin and Rust: Factory Method, Abstract Factory, Builder, Prototype, Singleton (via DI scope), Adapter, Bridge, Composite, Decorator, Facade, Flyweight, Proxy, Chain of Responsibility, Command, Iterator, Mediator, Memento, Observer, State, Strategy, Template Method and Visitor. Each comes with participants, a minimal idiomatic implementation, tests that pin its behaviour, thread-safety and memory notes, and the traps that break it (decorator order, observer leaks, mutable prototypes, state explosion). Reviews implementations for wrong participants, leaking abstractions, broken equality in flyweights, non-thread-safe singletons and visitors that must change with every new type. Use when implementing a specific design pattern or checking an implementation."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# GoF Pattern Implementer

Knowing a pattern's name is easy; implementing it so it survives the next change is not. Decorators applied in the wrong
order cache errors. Observers that never unsubscribe leak memory. Prototypes that share mutable lists corrupt each
other. Singletons initialised lazily without synchronisation get created twice under load. This skill implements the 23
GoF patterns in the idiom of the target language, with tests that pin the pattern's contract and notes on the traps.

## Trigger Conditions

Activate this skill when the user:
- Asks to implement a named design pattern in a specific language
- Wants an existing pattern implementation checked
- Needs tests that verify a pattern's behaviour

Choosing whether to use a pattern: [design-pattern-selector](../design-pattern-selector/SKILL.md). Focused refactorings: [strategy-pattern-refactorer](../strategy-pattern-refactorer/SKILL.md),
[observer-pattern-implementer](../observer-pattern-implementer/SKILL.md).

## Workflow

```
1. CONFIRM   -> the force the pattern addresses exists here (else: design-pattern-selector)
2. MAP       -> participants onto the user's domain names (no "ConcreteStrategyA")
3. IMPLEMENT -> idiomatic version for the language (references/creational-structural.md, references/behavioural.md)
4. TEST      -> tests for the pattern's contract (decorator order, state transitions, undo/redo)
5. TRAPS     -> thread safety, memory, equality, ordering; document in code comments where non-obvious
```

## Implementation Checklist

| Pattern | Contract to test | Trap |
|---------|------------------|------|
| Builder | Invalid combinations rejected at `build()` | Mutable builder reused across threads |
| Singleton | One instance per scope | Lazy init race; hidden global state; prefer DI singleton scope |
| Prototype | Clones independent from originals | Shallow copies of nested mutable state |
| Adapter | Adaptee types never escape | Translating errors and edge cases inconsistently |
| Decorator | Same interface; order of composition matters | Caching before validation; lost context/cancellation |
| Proxy | Transparent to callers | Hidden latency and failure modes of remote proxies |
| Composite | Operations recurse correctly; cycles prevented | Child management on leaves |
| Flyweight | Shared intrinsic state immutable | Extrinsic state stored inside the flyweight |
| Chain of Responsibility | Exactly one handler or explicit fall-through | Silent drop at the end of the chain |
| Command | Execute/undo symmetric; idempotent where retried | Commands capturing stale state |
| Memento | Restore yields previous state exactly | Exposing originator internals |
| Observer | Subscribers notified once; unsubscribe works | Leaks, re-entrancy, exceptions in one observer stopping others |
| State | Only allowed transitions possible | State explosion; scattered transition logic |
| Strategy | Strategies interchangeable behind one interface | Strategies needing caller internals |
| Template Method | Invariant steps cannot be overridden | Deep inheritance; prefer composition |
| Visitor | Every element type handled | Adding a type changes all visitors |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| GF001 | high | Thread-unsafe lazy singleton or shared mutable flyweight state |
| GF002 | medium | Participants leak implementation types (adapter returns vendor objects) |
| GF003 | medium | Observer without unsubscribe or error isolation |
| GF004 | medium | Shallow-copy prototypes sharing mutable state |
| GF005 | low | Generic participant names instead of domain names |
| GF006 | low | No tests for the pattern's contract |

## Output

Implementation in the target language with domain names, tests for the contract, notes on traps, and review findings for
existing code.

## Additional Resources

| File | Content |
|------|---------|
| [creational-structural.md](references/creational-structural.md) | Builder, factories, singleton via DI, prototype, adapter, decorator, proxy, composite, facade, flyweight, bridge |
| [behavioural.md](references/behavioural.md) | Strategy, state, observer, command with undo, chain, template method, visitor, mediator, memento, iterator; sources |
