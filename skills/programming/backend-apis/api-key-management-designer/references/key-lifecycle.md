# Key Lifecycle

## When API keys fit

| Option | Use when |
|--------|----------|
| API key | Developer-facing APIs, server-to-server, simple onboarding |
| OAuth client credentials | Enterprise integrations, short-lived tokens, central IdP, many APIs |
| OAuth (user delegation) | Acting on behalf of a user of another app |
| Signed requests (HMAC with key ID + secret, AWS SigV4 style) | Requests must be tamper-proof and non-replayable |
| mTLS / workload identity | Internal service-to-service |

## Generation

```python
import secrets, zlib, base64
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
def new_key(env: str) -> str:
    body = "".join(secrets.choice(ALPHABET) for _ in range(32))            # ~190 bits
    base = f"acme_{env}_{body}"
    return f"{base}_{zlib.crc32(base.encode()) & 0xFFFFFF:06x}"           # 24-bit checksum suffix
```

## Storage

| Column | Content |
|--------|---------|
| `id` | Public key ID (e.g. first 8 chars of the random part, also shown in UI) |
| `hash` | SHA-256 (or HMAC-SHA-256 with a server-side pepper) of the full key |
| `owner_type`, `owner_id` | User, service account or app |
| `org_id` | Tenant |
| `scopes` | e.g. `orders:read invoices:write` |
| `restrictions` | IP CIDRs, referrers, allowed resources |
| `env` | test / live |
| `created_at`, `expires_at`, `last_used_at`, `revoked_at` | Lifecycle |
| `description`, `created_by` | Accountability |

Fast hashes (SHA-256) are fine for keys because keys have high entropy; passwords need slow hashes (Argon2id, bcrypt)
because they don't.

## Rotation

1. Create a second key (customers can hold 2 active keys).
2. Customer deploys the new key.
3. `last_used_at` of the old key stops moving -> revoke it.
Offer "roll key" with a grace period (old key valid for N hours) for emergencies.

## Expiry

Default expiry for personal tokens (30-90 days, renewable); service keys can be long-lived but must be rotatable.
Notify owners before expiry (email + dashboard).

## Leak response

- Register prefixes with GitHub secret scanning partner programme (and GitLab, etc.) so leaked keys are reported to you.
- On report: auto-revoke or restrict, notify owner, log; give the owner a one-click replacement.
- Rate-limit and alert on unusual usage per key (new IPs, spikes, new endpoints).

## Audit

Log creation, scope changes, rotation, revocation (who/when) and per-key usage summaries; expose them to customers.
