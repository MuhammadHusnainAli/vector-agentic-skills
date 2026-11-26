# Domain Events and Testing

## After-commit dispatch

```python
class Order:
    def place(self):
        ...
        self.events.append(OrderPlaced(self.id, self.total))

# unit of work / repository
def commit(self):
    self.session.commit()
    for agg in self.seen:
        for e in agg.pull_events():
            dispatcher.dispatch(e)          # after commit: rolled-back work emits nothing
```
- In-transaction handlers (update another aggregate in the same DB transaction) run before commit; side effects (email,
  HTTP, broker publish) run after commit.
- If the process can crash between commit and dispatch and the side effect matters, write events to an outbox table in
  the transaction and dispatch from it.

## Framework support

| Framework | Mechanism |
|-----------|-----------|
| Spring | `@TransactionalEventListener(phase = AFTER_COMMIT)`; Spring Modulith event publication registry (outbox-like) |
| .NET (EF Core) | Collect events in `SaveChangesAsync` override; dispatch after; MediatR notifications |
| Django | `transaction.on_commit(lambda: ...)` |
| Rails | `after_commit` callbacks |
| Laravel | `ShouldDispatchAfterCommit` events |

## Tests

```python
def test_handlers_isolated():
    bus = EventBus(); calls = []
    bus.subscribe(OrderPlaced, lambda e: 1 / 0)
    bus.subscribe(OrderPlaced, calls.append)
    bus.publish(OrderPlaced("o1", 10))
    assert len(calls) == 1

def test_unsubscribe():
    bus = EventBus(); calls = []
    off = bus.subscribe(OrderPlaced, calls.append); off()
    bus.publish(OrderPlaced("o1", 10))
    assert calls == []

def test_no_event_on_rollback(uow, dispatcher_spy):
    with pytest.raises(PaymentFailed):
        place_order_that_fails(uow)
    assert dispatcher_spy.events == []
```

## Sources

Gamma et al., *Design Patterns* (Observer); Vaughn Vernon, *Implementing Domain-Driven Design* (domain events);
ReactiveX documentation; Reactive Streams specification (backpressure).
