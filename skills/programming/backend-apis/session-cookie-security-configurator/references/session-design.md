# Session Design

## Server-side store vs cookie session

| | Opaque ID + server store (Redis) | Encrypted/signed cookie session |
|---|---|---|
| Revocation | Immediate (delete the record) | Hard (needs a deny list or version check) |
| Size on every request | ~30-50 bytes | Grows with data (4 KB limit) |
| Store cost | Memory per active session | None |
| Scale | Store must handle a read per request | Stateless |
| Use | Default for apps with accounts | Small, low-risk state; or with a version check |

## Session IDs

- At least 128 bits of entropy from a CSPRNG (`secrets.token_urlsafe(32)`, `crypto.randomBytes(32)`).
- Store a hash of the ID server-side (a leaked store dump doesn't give live sessions).
- Never put user IDs or anything guessable in the ID.

## Lifecycle

| Event | Action |
|-------|--------|
| Login | Create a new session ID (never reuse the pre-login one: session fixation) |
| Privilege change (MFA step-up, role change, password change) | Rotate the ID; on password change revoke other sessions |
| Every request | Sliding idle timeout (e.g. 30 min-8 h by risk) |
| Absolute timeout | Re-authenticate after e.g. 12 h-30 days regardless of activity |
| Logout | Delete server-side record, expire the cookie (`Max-Age=0`), revoke refresh tokens |
| "Log out everywhere" | Delete all sessions for the user (index sessions by user ID) |

Store with the session: user ID, created_at, last_seen, auth level (MFA), IP/UA metadata for the user's device list.

## CSRF

1. `SameSite=Lax` or `Strict` on the session cookie.
2. For state-changing requests: synchronizer token (server stores, page embeds) or double-submit token (`__Host-csrf`
   cookie readable by JS + matching header), or for JSON APIs called by your SPA, require a custom header
   (`X-Requested-With`) plus CORS that doesn't allow other origins.
3. Check `Origin` (or `Sec-Fetch-Site`) on unsafe methods; reject cross-site.
4. Never change state on GET.

## Scaling the store

```
active sessions x (record size + key overhead) = memory
e.g. 5M active sessions x 400 bytes = 2 GB (plus Redis overhead ~1.5-2x) -> ~4 GB
lookups = authenticated requests/s (cache the session in-process for a few seconds to cut store reads at very high RPS)
```
- Redis with replication; TTL = idle timeout (refresh with `EXPIRE` at most once per minute per session to limit writes).
- No sticky sessions needed when the store is shared.
- Multi-region: route users to a home region, or replicate sessions; treat a store outage as "logged out" rather than
  "logged in as anyone".
