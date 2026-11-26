# Selection and Variants

## Where selection lives

One place: a registry, factory or the DI container. Callers ask for "the policy for X" and never switch themselves.

| Mechanism | Use |
|-----------|-----|
| Static map | Variants known at compile time |
| Registry with self-registration (plugins) | Variants contributed by modules/packages |
| DI container (keyed/named services) | Strategies with dependencies (`IPaymentProvider` keyed by provider) |
| Configuration | Per-tenant or per-environment choice (`pricing.strategy=tiered`) |
| Feature flags | Gradual rollout of a new strategy, A/B tests |

## DI examples

```csharp
services.AddKeyedScoped<IPaymentProvider, StripeProvider>("stripe");
services.AddKeyedScoped<IPaymentProvider, AdyenProvider>("adyen");
public class Checkout([FromKeyedServices("stripe")] IPaymentProvider p) { ... }   // or resolve by key at runtime
```
```java
@Component class PaymentProviders {                     // Spring injects all beans of the type
  private final Map<String, PaymentProvider> byName;
  PaymentProviders(List<PaymentProvider> all) { byName = all.stream().collect(toMap(PaymentProvider::name, p -> p)); }
  PaymentProvider forName(String n) { return Optional.ofNullable(byName.get(n)).orElseThrow(() -> new UnknownProvider(n)); }
}
```

## Go

```go
type Compressor interface { Compress(io.Writer) io.WriteCloser }
var compressors = map[string]Compressor{"gzip": gzipC{}, "zstd": zstdC{}}
func For(name string) (Compressor, error) { c, ok := compressors[name]; if !ok { return nil, fmt.Errorf("unknown compressor %q", name) }; return c, nil }
```

## Strategy-specific parameters

- Pass a context object with everything strategies may need (order, customer, now), not caller internals.
- Strategy-specific config at construction (`TieredPricing(tiers=[...])`), not as extra method parameters.

## Composition

Strategies can wrap others (`CappedPricing(inner=TieredPricing(...), cap=100)`), turning combinations into composition
rather than new classes per combination.

## Unknown variants

Fail loudly (exception, 422) for inputs that must be supported; use an explicit, tested fallback strategy only when the
business defines one.

## Sources

Gamma et al., *Design Patterns*; Martin Fowler, *Refactoring* (2nd ed.): "Replace Conditional with Polymorphism";
Joshua Kerievsky, *Refactoring to Patterns*: "Replace Conditional Logic with Strategy".
