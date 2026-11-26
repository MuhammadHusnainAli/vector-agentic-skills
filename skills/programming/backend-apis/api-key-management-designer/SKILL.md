---
name: api-key-management-designer
description: "Design API key systems for developer platforms and B2B APIs that are secure, revocable and fast at high request rates: key format with type prefixes and checksums (detectable by secret scanners), high-entropy generation, storing only hashes (and why fast hashes are right for keys but wrong for passwords), lookup by key ID prefix, scopes and per-key restrictions (IP, referrer, environment, resource), test vs live keys, rotation with overlap, expiry, revocation that propagates in seconds, last-used tracking, leak response with GitHub secret scanning partner programmes, per-key rate limits and quotas, verification caching at the edge, audit logs, and when to prefer OAuth client credentials or signed requests instead. Reviews designs for plaintext key storage, keys in URLs, keys without scopes or owners, no rotation path, and per-request database lookups at scale. Use when designing, building or reviewing API keys, personal access tokens or service tokens."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# API Key Management Designer

API keys are the simplest credential to hand a developer, and they get pasted into code, committed to GitHub, and shared
in Slack. A good key system assumes that will happen. Keys are recognisable so scanners catch leaks, stored only as hashes
so a database dump is useless, scoped so a leaked key can do little, and revocable in seconds without a database lookup
on every request. This skill designs that system end to end.

## Trigger Conditions

Activate this skill when the user:
- Issues API keys, personal access tokens or service tokens to customers or internal services
- Designs key storage, verification, scopes, rotation or revocation
- Responds to leaked keys or wants secret-scanning integration
- Decides between API keys, OAuth client credentials and signed requests

OAuth for machines: [oauth2-oidc-integration-guide](../oauth2-oidc-integration-guide/SKILL.md). Rate limits: [api-rate-limit-handler-writer](../api-rate-limit-handler-writer/SKILL.md). Permissions:
[rbac-permission-model-designer](../rbac-permission-model-designer/SKILL.md).

## Key Format

```
acme_live_k7Q2mZ9xR4tW8vB1nC6pL3sD5fH0jK_3f9a2c        prefix _ env _ 32+ random chars (base62) _ checksum
```
| Part | Purpose |
|------|---------|
| Product prefix (`acme_`) | Secret scanners and humans recognise it; GitHub partner programme patterns |
| Environment (`live_` / `test_`) | Test keys can't touch production data |
| Random part, at least 128 bits (e.g. 32 base62 chars) | Unguessable |
| Checksum (CRC32 of the rest) | Reject typos and random strings without a lookup; scanners cut false positives |

Show the full key once at creation; afterwards display only the prefix and last 4 characters.

## Workflow

```
1. DECIDE    -> API key vs OAuth client credentials vs signed requests (references/key-lifecycle.md)
2. FORMAT    -> prefix, env, random, checksum
3. STORE     -> key ID (first chars) + SHA-256(key) or HMAC-SHA-256(key, pepper); never plaintext
4. SCOPE     -> scopes, resource restrictions, IP/referrer allow-lists, owner (user or service account), expiry
5. VERIFY    -> checksum -> hash -> cache -> store; constant-time compare (references/verification-at-scale.md)
6. OPERATE   -> rotation with overlap, revocation propagation, last-used, leak response, audit
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| AK001 | high | Keys stored in plaintext or reversibly encrypted where a hash would do |
| AK002 | high | Keys accepted in URLs (logged everywhere) instead of a header |
| AK003 | high | Keys with full account access and no scopes |
| AK004 | high | No revocation, or revocation takes hours to propagate |
| AK005 | medium | No recognisable prefix (secret scanning can't find leaks) |
| AK006 | medium | No rotation path with overlapping validity |
| AK007 | medium | Database lookup on every request at high RPS (no cache) |
| AK008 | medium | No owner, description, last-used or expiry metadata |
| AK009 | low | Test and live keys indistinguishable |

## Output

Key format, data model, issuance and verification code outline, scopes, rotation and revocation design, leak response
runbook, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [key-lifecycle.md](references/key-lifecycle.md) | When to use keys, generation, storage, scopes, rotation, expiry, leak response, audit |
| [verification-at-scale.md](references/verification-at-scale.md) | Verification path, caching and revocation propagation, rate limits per key, edge verification |
