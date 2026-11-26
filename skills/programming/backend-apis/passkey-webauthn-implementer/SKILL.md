---
name: passkey-webauthn-implementer
description: "Implement passkeys (WebAuthn / FIDO2) for phishing-resistant sign-in on web, iOS and Android: registration and authentication ceremonies, server-generated challenges with expiry and single use, relying party ID and origin checks, user verification, resident (discoverable) credentials and autofill (conditional mediation), credential storage (credential ID, public key, sign count, transports, backup flags), synced vs device-bound passkeys, attestation choices, account recovery and fallback without reintroducing weak links, multiple passkeys per account, related origins, native app associations (apple-app-site-association, assetlinks.json), and libraries (SimpleWebAuthn, py_webauthn, webauthn4j, go-webauthn, Fido2NetLib). Reviews implementations for reused or long-lived challenges, unchecked origin or RP ID, missing user verification for sensitive actions, weak recovery paths and credential IDs not bound to users. Use when adding passkeys, replacing passwords or adding WebAuthn as a second factor."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Passkey / WebAuthn Implementer

Passkeys replace passwords with public-key credentials scoped to your domain, so they can't be phished, reused or leaked
in a breach. The cryptography is handled by the platform and a good library. The server's job is the ceremony details:
fresh single-use challenges, strict origin and RP ID checks, user verification where it matters, and an account recovery
path that doesn't quietly reintroduce the phishable password you just removed. This skill implements both ceremonies with
a vetted library and designs the account lifecycle around them.

## Trigger Conditions

Activate this skill when the user:
- Adds passkey sign-in, passwordless login or WebAuthn second factor
- Builds registration/authentication endpoints with a WebAuthn library
- Supports passkeys in iOS/Android apps alongside the web
- Designs account recovery or migration from passwords

Sessions after login: [session-cookie-security-configurator](../session-cookie-security-configurator/SKILL.md). OIDC providers that offer passkeys:
[oauth2-oidc-integration-guide](../oauth2-oidc-integration-guide/SKILL.md).

## Workflow

```
1. RP        -> RP ID (registrable domain, e.g. example.com) and allowed origins (references/ceremonies.md)
2. REGISTER  -> options (challenge, user handle, excludeCredentials, residentKey preferred, UV preferred) -> verify -> store
3. SIGN IN   -> options (challenge, empty allowCredentials for discoverable) + conditional UI autofill -> verify -> session
4. STORE     -> credential ID, public key, sign count, transports, backup eligible/state, user handle, created/last used
5. APPS      -> associated domains / asset links so native apps share passkeys with the website
6. RECOVERY  -> multiple passkeys, synced passkeys, verified email/identity recovery with step-up (references/rollout-and-recovery.md)
7. ROLLOUT   -> offer after password login, measure adoption, make passwords optional later
```

## Rules

| Rule | Why |
|------|-----|
| Challenges: 16+ random bytes, server-stored, single use, expire in minutes | Prevents replay |
| Verify origin and RP ID hash exactly; allow-list origins (web + app origins) | Phishing resistance depends on it |
| Require user verification for sign-in without password and for sensitive actions | Device possession alone isn't enough |
| User handle is a random ID, never email or username | Privacy; handles are stored on authenticators |
| Store and check credentials per user; reject unknown credential IDs | Account binding |
| Sign count: track it; treat decreases as a warning, not always an error (synced passkeys report 0) | Clone detection without false lockouts |
| Use a maintained library for parsing CBOR/COSE and verification | The format is intricate |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| PK001 | high | Challenge not single-use, not expiring, or generated client-side |
| PK002 | high | Origin or RP ID not verified (or wildcard origins) |
| PK003 | high | Account recovery via SMS/email link alone, bypassing passkey strength for high-value accounts |
| PK004 | medium | User verification not required for passwordless sign-in |
| PK005 | medium | User handle derived from email/username |
| PK006 | medium | Only one passkey allowed per account (lockout risk) |
| PK007 | low | No conditional UI (autofill) or no management page (rename, remove, last used) |

## Output

Endpoint designs and code for the stack's library, data model, client snippets (browser and native), recovery flow,
rollout plan and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [ceremonies.md](references/ceremonies.md) | Registration and authentication step by step, options, verification, data model, library snippets, native apps |
| [rollout-and-recovery.md](references/rollout-and-recovery.md) | Synced vs device-bound, attestation, recovery design, migration from passwords, UX and metrics |
