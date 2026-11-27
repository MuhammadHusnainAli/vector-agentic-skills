---
name: observer-pattern-implementer
description: "Implement the Observer pattern and its modern forms (event emitters, domain event dispatchers, reactive streams, signals) without the classic failures: memory leaks from forgotten subscriptions, one failing observer stopping the rest, re-entrant notifications, ordering assumptions, synchronous chains that hide control flow, and events published before the transaction commits. Covers push vs pull, typed events, subscription handles and disposal, error isolation, sync vs async dispatch, after-commit domain events, backpressure in reactive streams (RxJS, Reactor, Kotlin Flow), and testing observers. Examples in TypeScript, Python, Java, C# and Kotlin. Reviews implementations for missing unsubscribe, exceptions propagating to publishers, events fired inside transactions, observers mutating the subject during notification and untyped string event names. Use when implementing notifications, event emitters or domain events."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Observer Pattern Implementer

Observer lets a subject notify dependents without knowing who they are. That decoupling is why every UI framework,
event emitter and domain event system uses it, and why it causes so many subtle bugs. Subscriptions outlive the
component and leak. One observer throws and the rest never run. An observer changes the subject mid-notification. And a
"customer registered" event goes out before the database transaction commits, then the transaction rolls back. This
skill implements Observer with typed events, disposable subscriptions, isolated failures and well-defined dispatch timing.

## Trigger Conditions

Activate this skill when the user:
- Implements an event emitter, listener registry, domain events or reactive stream
- Has memory leaks from listeners, handlers that never run, or events for rolled-back changes
- Chooses between synchronous observers, async dispatch, message brokers and reactive streams

Events between services: [event-driven-architecture-designer](../event-driven-architecture-designer/SKILL.md). Domain event catalogue: [domain-event-catalog-writer](../domain-event-catalog-writer/SKILL.md).

## Choosing the Form

| Need | Form |
|------|------|
| In-process, same transaction, few handlers | Synchronous dispatcher with error policy |
| In-process, after commit, side effects (email) | After-commit dispatch, or outbox for reliability |
| Streams of values over time, operators, backpressure | Reactive streams (RxJS, Reactor, Flow) |
| UI state propagation | Framework signals/observables |
| Across processes/services | Message broker (not in-process Observer) |

## Workflow

```
1. EVENTS    -> typed event classes/unions, past tense, immutable (references/observer-implementations.md)
2. SUBSCRIBE -> return a disposable handle; tie lifetime to the owner (component unmount, scope end)
3. DISPATCH  -> sync or async; ordering guarantees stated; snapshot the subscriber list
4. ERRORS    -> isolate per observer; log with context; policy: continue, collect or fail
5. TIMING    -> domain events dispatched after commit (or via outbox) (references/domain-events-and-testing.md)
6. TEST      -> notification, unsubscribe, error isolation, no notification on rollback
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| OB001 | high | Side-effect events dispatched inside a transaction that may roll back |
| OB002 | high | Subscriptions never disposed (leaks, handlers on dead objects) |
| OB003 | medium | One observer's exception stops notification of others or fails the publisher unexpectedly |
| OB004 | medium | Observers modify the subject or subscribe/unsubscribe during dispatch without a snapshot |
| OB005 | medium | Business flow depends on observer ordering that isn't guaranteed |
| OB006 | low | Stringly-typed event names and untyped payloads |

## Output

Event types, dispatcher or emitter implementation, subscription lifetime handling, error and timing policies, tests, and
review findings.

## Additional Resources

| File | Content |
|------|---------|
| [observer-implementations.md](references/observer-implementations.md) | Typed emitters in TypeScript, Python, C#, Java; weak references; reactive streams and backpressure |
| [domain-events-and-testing.md](references/domain-events-and-testing.md) | After-commit dispatch, outbox handoff, framework support, tests for observers, sources |
