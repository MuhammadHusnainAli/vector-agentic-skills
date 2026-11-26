# SDK Ergonomics

## Client construction

```ts
const acme = new Acme({
  apiKey: process.env.ACME_API_KEY,           // or a token provider callback
  baseUrl: "https://api.acme.com/v1",         // overridable for sandbox
  timeoutMs: 30_000,
  maxRetries: 2,
  fetch: customFetch,                         // injectable for proxies and tests
});
```
Defaults safe for production; everything overridable per request (`{ timeoutMs, idempotencyKey, signal }`).

## Retries

Retry connection errors, 408, 429 (respect Retry-After), 5xx for idempotent methods, and POSTs only with an idempotency
key (generate one automatically per call so retries are safe). Exponential backoff with jitter; expose `maxRetries`.

## Pagination

```ts
for await (const order of acme.orders.list({ status: "paid" })) { ... }   // auto-paginating iterator
const page = await acme.orders.list({ limit: 50 }).firstPage();           // manual control
```
Python: iterators/async iterators; Go: iterator with `Next()`/`Err()` or `iter.Seq2` in Go 1.23+.

## Errors

```ts
try { await acme.payments.create(...) }
catch (e) {
  if (e instanceof Acme.RateLimitError) ...
  if (e instanceof Acme.APIError) console.log(e.status, e.code, e.requestId, e.message);
}
```
Map problem-details `code` to typed errors; always expose the request ID for support.

## Forward compatibility

- Enums: generated as string unions plus an "unknown" fallback; never throw on unknown values.
- Unknown fields: ignored or kept in an `additionalProperties` bag; never fail deserialisation.
- New optional request fields don't change existing method signatures (options objects/builders, not positional args).

## Webhooks

Ship `acme.webhooks.verify(rawBody, headers, secret)` returning a typed event, using the same scheme as the server.

## Versioning

- SDK semver independent of, but mapped to, the API version; document the mapping.
- A new required API field or removed endpoint is a major SDK release; deprecations marked with language-native
  annotations (`@deprecated`, `[Obsolete]`, `warnings.warn`).

## Documentation

README with install, auth, first call, pagination, errors, retries, webhooks; generated reference; examples per
operation (from spec examples); migration guides for majors.

## Tests

Unit tests for the hand-written layer; generated model round-trip tests; integration tests against a Prism mock in CI
and a sandbox nightly.
