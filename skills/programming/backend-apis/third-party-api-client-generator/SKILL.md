---
name: third-party-api-client-generator
description: "Build production-grade clients for third-party APIs (payments, CRMs, shipping, messaging, LLM providers, internal partner APIs): a typed wrapper behind a domain interface, configuration per environment, authentication with token caching and refresh, connection pooling and keep-alive, separate connect/read/total timeouts, retries only for safe cases with backoff and jitter, honouring 429 and Retry-After, client-side rate limiting and concurrency caps, circuit breakers and fallbacks, pagination helpers, error mapping to domain errors, idempotency keys for writes, request IDs, logging with secret and PII redaction, metrics per endpoint, API version pinning, sandbox use, and tests with recorded fixtures, fakes and contract checks. Generates from an OpenAPI spec when the vendor provides one. Reviews clients for missing timeouts, unsafe retries, ignored rate limits, leaked vendor types and logged secrets. Use when integrating with any external HTTP API."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Third-Party API Client Generator

Every third-party API will be slow, rate-limited, down, or subtly changed at some point. A client written as scattered
`requests.post(...)` calls spreads those failures through the codebase. You get a hung worker because there was no
timeout, a duplicate charge because a POST was retried, or a ban because 429s were ignored. A good integration is one
module: a typed client behind an interface the business code owns, with timeouts, retries, rate limits, circuit breaking
and error mapping built in once.

## Trigger Conditions

Activate this skill when the user:
- Integrates with an external HTTP API, or wraps a vendor SDK
- Has outages or slowdowns caused by a vendor, rate-limit bans, or duplicate side effects from retries
- Wants a typed client generated from a vendor's OpenAPI spec
- Reviews integration code

Retry math: [retry-backoff-policy-designer](../retry-backoff-policy-designer/SKILL.md). Rate limits: [api-rate-limit-handler-writer](../api-rate-limit-handler-writer/SKILL.md). Generated SDKs:
[sdk-from-openapi-generator](../sdk-from-openapi-generator/SKILL.md). Stripe specifics: [stripe-payment-integration-guide](../stripe-payment-integration-guide/SKILL.md). Incoming webhooks:
[webhook-receiver-builder](../webhook-receiver-builder/SKILL.md).

## Architecture

```
business code -> PaymentGateway (interface you own: charge(), refund())
                    -> StripePaymentGateway (adapter: maps domain <-> vendor)
                        -> HTTP client (pooling, timeouts, auth, retries, rate limit, breaker, metrics, redaction)
```
Business code never imports vendor types or handles vendor error codes; the adapter maps them.

## Workflow

```
1. CONTRACT  -> interface in domain terms; list vendor operations used; idempotency of each (references/client-architecture.md)
2. GENERATE  -> from the vendor's OpenAPI (or use their official SDK) for types; wrap it
3. TRANSPORT -> pooled HTTP client; timeouts connect 1-3 s, read per endpoint, total deadline
4. AUTH      -> credentials from a secret store; token cache with refresh before expiry
5. RESILIENCE-> retries (safe calls), Retry-After, rate limiter, concurrency cap, circuit breaker (references/resilience-and-testing.md)
6. ERRORS    -> map to domain errors: retryable, rejected (with reason), not found, auth, unavailable
7. OBSERVE   -> metrics per endpoint/status, latency, retries, breaker state; redacted logs with request IDs
8. TEST      -> unit tests with a fake; recorded fixtures; sandbox contract tests on a schedule
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| TP001 | high | No timeouts (or only a connect timeout) |
| TP002 | high | Retrying non-idempotent calls without an idempotency key |
| TP003 | high | Secrets or personal data in logs |
| TP004 | medium | 429/Retry-After ignored; no client-side rate limiting |
| TP005 | medium | Vendor types and errors leak into business code |
| TP006 | medium | No circuit breaker or fallback for a non-critical dependency |
| TP007 | medium | New HTTP client/connection per call |
| TP008 | low | API version not pinned; no metrics per endpoint |

## Output

Interface, adapter and client code for the stack, configuration, resilience settings, error mapping table, metrics and
logging, tests and fixtures, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [client-architecture.md](references/client-architecture.md) | Interface/adapter split, generated vs hand-written, auth, pagination helpers, errors, versioning, examples |
| [resilience-and-testing.md](references/resilience-and-testing.md) | Timeouts, retries, rate limits, bulkheads, circuit breakers, fallbacks, observability, testing strategy |
