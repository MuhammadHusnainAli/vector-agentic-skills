# Behavioural Patterns

## State (TypeScript, transition table)

```ts
type Status = "draft" | "submitted" | "approved" | "rejected";
const transitions: Record<Status, Partial<Record<Action, Status>>> = {
  draft: { submit: "submitted" }, submitted: { approve: "approved", reject: "rejected" }, approved: {}, rejected: { revise: "draft" },
};
function apply(s: Status, a: Action): Status {
  const next = transitions[s][a];
  if (!next) throw new InvalidTransition(s, a);
  return next;
}
```
Use State classes when each state has substantial behaviour beyond transitions.

## Observer (Python, leak- and error-safe)

```python
class EventBus:
    def __init__(self): self._subs: dict[type, list[Callable]] = defaultdict(list)
    def subscribe(self, event_type, handler) -> Callable[[], None]:
        self._subs[event_type].append(handler)
        return lambda: self._subs[event_type].remove(handler)        # unsubscribe handle
    def publish(self, event):
        for h in list(self._subs[type(event)]):                       # copy: handlers may unsubscribe
            try: h(event)
            except Exception: log.exception("handler failed", extra={"handler": h})   # isolate failures
```

## Command with undo

```ts
interface Command { execute(): void; undo(): void }
class History { private done: Command[] = []; private undone: Command[] = [];
  run(c: Command) { c.execute(); this.done.push(c); this.undone = []; }
  undo() { const c = this.done.pop(); if (c) { c.undo(); this.undone.push(c); } }
  redo() { const c = this.undone.pop(); if (c) { c.execute(); this.done.push(c); } } }
```
Test: execute -> undo returns exactly the previous state; redo after a new command is cleared.

## Chain of Responsibility

Ordered list of handlers; each returns a result or passes; the chain ends with an explicit default (reject/404), never a
silent drop. Middleware stacks are the common form.

## Template Method -> composition

```python
def run_import(read: Callable[[], Iterable[Row]], transform: Callable[[Row], Record], write: Callable[[list[Record]], None]):
    batch = [transform(r) for r in read()]
    validate(batch)              # invariant step stays fixed
    write(batch)
```

## Visitor vs pattern matching

Use Visitor only when the language lacks exhaustive pattern matching and the type hierarchy is stable; otherwise sealed
types + `switch`/`match`.

## Mediator

A coordinator owning interactions among UI widgets or services; keep it focused on coordination, not business logic.

## Memento

Snapshot as an opaque, immutable object created by the originator; store mementos with size limits.

## Iterator

Generators/iterators of the language; for paginated APIs, an async iterator hiding cursors.

## Sources

Gamma et al., *Design Patterns* (1994); Eric Freeman and Elisabeth Robson, *Head First Design Patterns* (2nd ed.);
refactoring.guru pattern catalogue; Joshua Bloch, *Effective Java* (builder, singleton items).
