# Verification at Scale

## Path per request

```
1. Read key from header (Authorization: Bearer acme_live_... or X-API-Key); reject keys in query strings
2. Parse prefix/env; verify checksum -> reject garbage without any lookup (cheap DoS protection)
3. hash = SHA-256(key)
4. Look up hash in local cache (in-process LRU, TTL 30-60 s) -> Redis -> database
5. Check revoked/expired, env matches deployment, restrictions (IP, referrer), scopes for the route
6. Rate limit by key ID; attach principal (org, owner, scopes) to the request context
7. Update last_used_at asynchronously (batched, at most once per key per minute)
```
Compare hashes, not raw keys; when comparing secrets directly, use constant-time comparison.

## Caching and revocation

- At 1M rps with 100k active keys, per-request database lookups are impossible; cache verified keys in-process with a
  short TTL.
- Revocation propagation: publish revocations (Redis pub/sub, Kafka) to all instances to evict cache entries immediately;
  the TTL bounds the worst case if a message is missed.
- Negative caching for unknown hashes (short TTL) to absorb brute-force traffic.

## Edge verification

Verify keys at the API gateway/edge so invalid traffic never reaches services; forward a signed internal identity
(header signed by the gateway, or an internal JWT) to services.

## Rate limits and quotas per key

- Token bucket per key ID (burst + sustained rate), enforced at the edge with a distributed counter (Redis, or local
  buckets with periodic sync for very high RPS).
- Quotas per plan (monthly calls) tracked asynchronously from usage events.
- Response headers: `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`, `Retry-After` on 429.

## Monitoring

- Requests per key, error rate per key, top keys by traffic; alerts on anomalies.
- Auth failure rate by prefix (spikes indicate leaked or brute-forced keys).
