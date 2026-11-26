# Client Architecture

## Interface and adapter

```python
class ShippingRates(Protocol):                       # owned by the domain
    def quote(self, parcel: Parcel, destination: Address) -> list[RateQuote]: ...

class ShipFastAdapter:                               # knows the vendor
    def __init__(self, http: VendorHttp): self.http = http
    def quote(self, parcel, destination):
        resp = self.http.post("/v2/rates", json=to_vendor(parcel, destination), idempotent=True)
        return [from_vendor(r) for r in resp["rates"]]
```
Swapping vendors, adding a second vendor, or faking in tests touches only the adapter.

## Generated or hand-written

| Option | When |
|--------|------|
| Official SDK | Well-maintained SDK exists: wrap it, configure its timeouts/retries |
| Generated from OpenAPI | Good spec, no SDK: generate types and low-level client (see sdk-from-openapi-generator) |
| Hand-written thin client | Few endpoints, poor spec |

Always wrap: SDK defaults (infinite timeouts, aggressive retries, global singletons) often don't fit production.

## Transport (Python httpx example)

```python
client = httpx.Client(
    base_url=settings.vendor_url,
    timeout=httpx.Timeout(connect=2.0, read=10.0, write=10.0, pool=2.0),
    limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
    headers={"User-Agent": "acme-orders/1.42", "Vendor-Version": "2025-06-01"},
    event_hooks={"request": [add_auth, add_request_id], "response": [record_metrics]},
)
```
Node: undici `Agent` with keep-alive and `headersTimeout`/`bodyTimeout`; Go: one `http.Client` with `Timeout` and a tuned
`Transport` (`MaxIdleConnsPerHost`); Java: one `HttpClient` with `connectTimeout` + per-request timeouts.

## Auth

- API keys from a secret manager, injected per request; rotate without redeploys.
- OAuth client credentials: cache token until ~60 s before expiry; single-flight refresh; on 401 refresh once and retry.

## Pagination helpers

Expose iterators over vendor pagination (`for invoice in client.invoices.iter(since=...)`), with page size caps, rate
limiting between pages, and checkpoints for long syncs.

## Error mapping

| Vendor response | Domain error | Retry? |
|-----------------|--------------|--------|
| Timeout, connection reset, 502/503/504 | `VendorUnavailable` | Yes (if idempotent) |
| 429 | `VendorRateLimited(retry_after)` | Yes, after delay |
| 400/422 with vendor code | `VendorRejected(reason)` mapped to a business reason | No |
| 401/403 | `VendorAuthError` | No (alert) |
| 404 | `NotFound` | No |
| 409 duplicate | Treat as success if idempotent replay | No |

## Versioning

Pin the vendor API version (header or URL); subscribe to changelogs; test against the next version in the sandbox before
switching; record the version in logs.
