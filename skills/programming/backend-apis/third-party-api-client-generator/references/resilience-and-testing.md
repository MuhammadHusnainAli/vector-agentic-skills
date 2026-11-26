# Resilience and Testing

## Timeouts

| Timeout | Typical |
|---------|---------|
| Connect | 1-3 s |
| Read (per endpoint) | p99 of the endpoint x 2-3 (e.g. 5-15 s; longer for known slow operations) |
| Total deadline | Less than the caller's remaining deadline |
| Pool acquire | 1-2 s |

## Retries

- Retry: timeouts and connection errors on idempotent calls, 502/503/504, 429 (after Retry-After), writes with an
  idempotency key.
- Don't retry: 4xx other than 408/429, non-idempotent writes without keys.
- Exponential backoff with full jitter, max 2-4 attempts, within the total deadline; retry budget (e.g. retries <= 10% of
  calls) so an outage doesn't triple traffic.

## Rate limits and bulkheads

- Client-side token bucket matching the vendor's limit (shared across instances via Redis if the limit is per account).
- Concurrency cap per vendor (semaphore) so a slow vendor can't consume every worker thread.
- Separate pools/queues for critical vs bulk vendor calls.

## Circuit breaker

Open after a failure rate threshold (e.g. 50% over 20 calls) or consecutive timeouts; half-open probes after a cool-down;
while open, fail fast with `VendorUnavailable` and use a fallback:

| Dependency | Fallback |
|------------|----------|
| Shipping rate quotes | Cached rates or flat rates |
| Address validation | Accept and validate later |
| Recommendations | Popular items |
| Payments | No fallback: fail clearly, queue for retry if the flow allows |

Libraries: Resilience4j (Java), Polly (.NET), `tenacity` + `pybreaker` (Python), `cockatiel`/`opossum` (Node),
`sony/gobreaker` (Go).

## Observability

- Metrics per vendor and endpoint: calls, status codes, latency histograms, retries, rate-limit hits, breaker state.
- Logs: method, path template, status, duration, vendor request ID, your request ID; redact tokens, keys, card data,
  personal data (allow-list fields instead of deny-list).
- Traces: client spans with vendor name.

## Testing

| Layer | How |
|-------|-----|
| Business logic | Fake implementing the domain interface |
| Adapter mapping | Recorded fixtures (VCR.py, Polly.JS, WireMock) of real responses, scrubbed |
| Resilience | Simulated timeouts, 429s, 503s, malformed bodies (WireMock/Toxiproxy) |
| Contract | Scheduled tests against the vendor sandbox to catch API changes |
