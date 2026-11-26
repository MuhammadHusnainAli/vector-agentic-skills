# Rollout and Recovery

## Synced vs device-bound

| Type | Examples | Pros | Cons |
|------|----------|------|------|
| Synced (multi-device) | iCloud Keychain, Google Password Manager, 1Password, Bitwarden | Survive device loss; best UX | Security depends on the sync account |
| Device-bound | Security keys (YubiKey), some enterprise platform authenticators | Highest assurance; attestation | Lose device = lose credential |

Consumer apps: accept synced passkeys. High-assurance/enterprise: require device-bound for admins via attestation and
AAGUID allow-lists.

## Attestation

- `none` for consumer apps (privacy, simplicity).
- `direct`/`enterprise` + FIDO Metadata Service checks only when policy requires specific authenticator models.

## Recovery (the weakest link decides security)

| Approach | Assurance | Notes |
|----------|-----------|-------|
| Multiple passkeys (encourage a second device or security key) | High | Prompt after first registration |
| Synced passkeys | High (as strong as the sync account) | Covers most device loss |
| Recovery codes (one-time, shown once, stored hashed) | Medium-high | For users without a second device |
| Email magic link | Medium | Acceptable for low-risk apps; add delay + notification |
| Identity verification / support process | Varies | High-value accounts; slow by design |

After recovery: force registering a new passkey, notify on all channels, and consider a cool-down before sensitive
actions (payouts, email change).

## Migration from passwords

1. Offer "create a passkey" after a successful password sign-in and in settings.
2. Use conditional UI so passkeys appear in the username field autofill.
3. Track adoption (accounts with passkeys, sign-ins by method, failures).
4. Let users remove their password once they have passkeys (and a recovery option).
5. Keep phishing-resistant MFA for remaining password users.

## UX details

- Name passkeys automatically from the AAGUID/provider ("iCloud Keychain") and let users rename.
- Show last used and allow removal; never let users remove their last sign-in method without a recovery path.
- Handle `NotAllowedError` (user cancelled or timed out) quietly, and `InvalidStateError` (already registered) with a message.
- Cross-device sign-in (hybrid, QR code) works without setup; mention it on shared or new computers.

## Metrics

Registration completion rate, sign-in success rate by method, recovery requests per 1,000 users, support tickets.
