# Library Configurations

**Python (tenacity)**
```python
@retry(retry=retry_if_exception_type((httpx.ConnectError, httpx.ReadTimeout, TransientStatus)),
       wait=wait_random_exponential(multiplier=0.1, max=5),      # full jitter, base 100 ms, cap 5 s
       stop=(stop_after_attempt(4) | stop_after_delay(10)),
       reraise=True)
def fetch(): ...
```

**.NET (Polly v8 resilience pipeline)**
```csharp
builder.AddRetry(new RetryStrategyOptions {
    ShouldHandle = new PredicateBuilder().Handle<HttpRequestException>().Handle<TimeoutRejectedException>(),
    BackoffType = DelayBackoffType.Exponential, UseJitter = true,
    Delay = TimeSpan.FromMilliseconds(100), MaxDelay = TimeSpan.FromSeconds(5), MaxRetryAttempts = 3 })
  .AddTimeout(TimeSpan.FromSeconds(2))
  .AddCircuitBreaker(new CircuitBreakerStrategyOptions { FailureRatio = 0.5, MinimumThroughput = 20 });
```
`Microsoft.Extensions.Http.Resilience` `AddStandardResilienceHandler()` gives sensible defaults for HttpClient.

**Java (Resilience4j)**
```java
RetryConfig cfg = RetryConfig.custom().maxAttempts(4)
    .intervalFunction(IntervalFunction.ofExponentialRandomBackoff(100, 2.0, 0.5, 5000))
    .retryExceptions(IOException.class, TimeoutException.class).build();
```

**gRPC service config**: `retryPolicy` with `maxAttempts`, `initialBackoff`, `maxBackoff`, `backoffMultiplier`,
`retryableStatusCodes`, plus `retryThrottling` (see grpc-service-scaffolder).

**AWS SDKs**: retry modes `standard` (3 attempts, jittered exponential, retry quota) or `adaptive` (adds client-side rate
limiting); configure `max_attempts`.

**Node (cockatiel)**
```ts
const policy = wrap(retry(handleAll, { maxAttempts: 3, backoff: new ExponentialBackoff({ initialDelay: 100, maxDelay: 5000 }) }),
                    circuitBreaker(handleAll, { halfOpenAfter: 10_000, breaker: new ConsecutiveBreaker(5) }));
```

**Go**: `github.com/cenkalti/backoff/v5` (`NewExponentialBackOff` with randomization factor, `MaxElapsedTime`), or
`hashicorp/go-retryablehttp` for HTTP; always pass a context with a deadline.

**Envoy / Istio**
```yaml
retries: { attempts: 2, perTryTimeout: 1s, retryOn: "connect-failure,refused-stream,unavailable,cancelled,retriable-status-codes",
           retriableStatusCodes: [503] }
```
Envoy also supports `retry_budget` on clusters. Don't stack mesh retries on top of application retries.
