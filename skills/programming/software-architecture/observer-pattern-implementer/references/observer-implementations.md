# Observer Implementations

## TypeScript: typed emitter with disposables

```ts
type Events = { orderPlaced: { orderId: string; total: number }; orderCancelled: { orderId: string } };
type Handler<T> = (payload: T) => void;

export class Emitter<E extends Record<string, unknown>> {
  private handlers: { [K in keyof E]?: Set<Handler<E[K]>> } = {};
  on<K extends keyof E>(event: K, h: Handler<E[K]>): () => void {
    (this.handlers[event] ??= new Set()).add(h);
    return () => this.handlers[event]?.delete(h);                 // disposable
  }
  emit<K extends keyof E>(event: K, payload: E[K]): void {
    for (const h of [...(this.handlers[event] ?? [])]) {          // snapshot
      try { h(payload); } catch (err) { reportError(err, { event }); }   // isolate
    }
  }
}
// React: useEffect(() => bus.on("orderPlaced", refresh), []);    // returned function unsubscribes on unmount
```
Use `AbortSignal` for bulk disposal: `bus.on("x", h, { signal })` in DOM `EventTarget`.

## Python

See the EventBus in gof-pattern-implementer (subscribe returns an unsubscribe callable, handlers isolated). For objects
that shouldn't be kept alive by subscriptions, store `weakref.WeakMethod(handler)`.

## C#

```csharp
public event EventHandler<OrderPlaced>? OrderPlaced;
protected virtual void OnOrderPlaced(OrderPlaced e)
{
    foreach (EventHandler<OrderPlaced> h in OrderPlaced?.GetInvocationList() ?? Array.Empty<Delegate>())
        try { h(this, e); } catch (Exception ex) { _log.LogError(ex, "OrderPlaced handler failed"); }
}
```
Unsubscribe (`-=`) in `Dispose`; long-lived publishers with short-lived subscribers are the classic leak.

## Java

`PropertyChangeSupport` for beans; Spring `ApplicationEventPublisher` + `@EventListener`; for custom code, a
`CopyOnWriteArrayList` of listeners (safe iteration while modifying).

## Reactive streams

| Library | Notes |
|---------|-------|
| RxJS | `Subject`/`BehaviorSubject`; always `unsubscribe` or use `takeUntil(destroy$)` |
| Project Reactor / RxJava | Backpressure strategies: buffer, drop, latest; `onErrorContinue` with care |
| Kotlin Flow / StateFlow / SharedFlow | Structured concurrency cancels collection with the scope |
| Signals (Angular, Solid, Preact, Vue refs) | Fine-grained UI observers with automatic dependency tracking |

Backpressure: decide what happens when producers outpace consumers (buffer with bound, drop oldest, sample latest).
