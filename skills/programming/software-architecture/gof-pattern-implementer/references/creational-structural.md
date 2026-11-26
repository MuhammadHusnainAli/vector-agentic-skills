# Creational and Structural Patterns

## Builder (Java, staged validation)

```java
public final class HttpRequestSpec {
  private final URI uri; private final Duration timeout; private final Map<String, String> headers;
  private HttpRequestSpec(Builder b) { uri = b.uri; timeout = b.timeout; headers = Map.copyOf(b.headers); }
  public static Builder to(URI uri) { return new Builder(uri); }
  public static final class Builder {
    private final URI uri; private Duration timeout = Duration.ofSeconds(10); private final Map<String, String> headers = new HashMap<>();
    private Builder(URI uri) { this.uri = Objects.requireNonNull(uri); }
    public Builder timeout(Duration t) { if (t.isNegative() || t.isZero()) throw new IllegalArgumentException("timeout"); timeout = t; return this; }
    public Builder header(String k, String v) { headers.put(k, v); return this; }
    public HttpRequestSpec build() { return new HttpRequestSpec(this); }
  }
}
```
Python/Kotlin/C#: prefer dataclasses/named arguments/records with validation in `__post_init__`/init blocks.

## Factory function (TypeScript)

```ts
export function createStorage(cfg: StorageConfig): BlobStorage {
  switch (cfg.kind) {
    case "s3": return new S3Storage(cfg.bucket);
    case "gcs": return new GcsStorage(cfg.bucket);
    case "memory": return new MemoryStorage();
  }
}
```

## Singleton

Let the container own it (`services.AddSingleton<IClock, SystemClock>()`, Spring default scope, a module-level instance
built in `main`). If a hand-written lazy singleton is unavoidable: Java holder idiom or `enum`, C# `Lazy<T>`, Go
`sync.Once`, Python module-level instance.

## Prototype

Deep-copy nested mutable state (`copy.deepcopy`, `structuredClone`, copy constructors); prefer immutable objects plus
`with`/`copy(...)` updates.

## Adapter (Python)

```python
class StripePayments(Payments):            # port defined by the core
    def __init__(self, client: stripe.StripeClient): self._c = client
    def charge(self, customer: Customer, amount: Money) -> PaymentId:
        try:
            intent = self._c.payment_intents.create(params={"amount": amount.minor_units, "currency": amount.currency.lower(), "customer": customer.psp_id})
        except stripe.CardError as e:
            raise PaymentDeclined(e.code) from e   # translate errors too
        return PaymentId(intent.id)
```

## Decorator (Go middleware)

```go
func WithTimeout(d time.Duration) func(http.Handler) http.Handler { ... }
handler := WithLogging(WithAuth(WithTimeout(5*time.Second)(api)))   // outermost first: logging sees auth failures
```
Order rule: put metrics/logging outermost, then auth, then caching, then retries closest to the call.

## Proxy

Caching proxy, lazy-loading proxy, protection proxy; make remote proxies explicit in names (`RemoteInventory`) and
signatures (async, errors) so callers know they cross a network.

## Composite

```ts
type Node = { kind: "file"; size: number } | { kind: "dir"; children: Node[] };
const size = (n: Node): number => n.kind === "file" ? n.size : n.children.reduce((s, c) => s + size(c), 0);
```

## Facade

A small module exposing the 3-5 operations most callers need; it delegates, doesn't accumulate logic.

## Flyweight

Intern immutable shared state (glyphs, map tiles, parsed templates) in a factory cache keyed by intrinsic state; pass
extrinsic state (position) per call. Measure memory before and after.

## Bridge

Two independent dimensions (notification type x channel): `Notification` holds a `Channel`; avoid classes per combination.
