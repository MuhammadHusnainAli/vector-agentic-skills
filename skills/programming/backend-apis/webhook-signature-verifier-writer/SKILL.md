---
name: webhook-signature-verifier-writer
description: "Write correct webhook signature verification for receiving and signing for sending: HMAC-SHA256 over the exact raw body, provider schemes (Stripe, GitHub, Slack, Shopify, Twilio, Standard Webhooks/Svix), timestamp tolerance against replay, constant-time comparison, multiple signatures during secret rotation, base64 vs hex encodings, raw body access per framework, asymmetric signatures (Ed25519) where providers use them, and a design for signing your own outgoing webhooks to the Standard Webhooks spec. Ships verify_signature.py, which verifies or generates signatures for Stripe, GitHub, Slack, Shopify, Standard Webhooks and generic HMAC with replay checks (validated against GitHub's documented example and the Standard Webhooks test vector) so you can debug 'signature mismatch' errors locally. Reviews code for verifying re-serialised JSON, == string comparison, missing timestamp checks, secrets in code and verification after side effects. Use when implementing or debugging webhook signatures."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Webhook Signature Verifier Writer

Almost every "webhook signature mismatch" has one of three causes. The framework parsed the JSON before you got the bytes,
so the body you hash isn't the body that was signed. The wrong encoding was used (hex vs base64). Or the timestamp wasn't
part of the signed string. On the security side, comparing with `==` leaks timing, and skipping the timestamp check lets
captured requests be replayed forever. This skill writes verification code per provider, and signing code for your own
webhooks, and debugs mismatches with `scripts/verify_signature.py`.

## Trigger Conditions

Activate this skill when the user:
- Verifies webhooks from Stripe, GitHub, Slack, Shopify, Twilio, Svix-based providers or partners
- Gets "invalid signature" errors
- Sends webhooks to customers and needs a signing scheme
- Reviews webhook security

Receiver architecture (enqueue, dedupe, ordering): [webhook-receiver-builder](../webhook-receiver-builder/SKILL.md). Stripe flows:
[stripe-payment-integration-guide](../stripe-payment-integration-guide/SKILL.md).

## Provider Schemes

| Provider | Header(s) | Signed string | Encoding | Replay window |
|----------|-----------|---------------|----------|---------------|
| Stripe | `Stripe-Signature: t=..,v1=..` | `{t}.{body}` | hex | 300 s (library default) |
| GitHub | `X-Hub-Signature-256: sha256=..` | body | hex | none (use delivery ID dedupe) |
| Slack | `X-Slack-Request-Timestamp`, `X-Slack-Signature: v0=..` | `v0:{ts}:{body}` | hex | 300 s |
| Shopify | `X-Shopify-Hmac-Sha256` | body | base64 | none |
| Standard Webhooks / Svix | `webhook-id`, `webhook-timestamp`, `webhook-signature: v1,..` | `{id}.{ts}.{body}` | base64 (key is base64 after `whsec_`) | 300 s recommended |
| Twilio | `X-Twilio-Signature` | URL + sorted POST params (HMAC-SHA1) | base64 | none |

## Workflow

```
1. RAW BODY  -> get the exact bytes before any parser (references/verification-code.md)
2. VERIFY    -> provider SDK helper when available; otherwise the scheme above with constant-time compare
3. REPLAY    -> enforce timestamp tolerance; dedupe by event/delivery ID
4. ROTATE    -> accept any of several active secrets / signatures during rotation
5. DEBUG     -> python scripts/verify_signature.py --provider P --secret S --body raw.bin --signature "..." [--timestamp T]
6. OUTGOING  -> sign your own webhooks with Standard Webhooks (references/signing-outgoing-webhooks.md)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| WS001 | high | Signature computed over parsed/re-serialised JSON instead of raw bytes |
| WS002 | high | `==` comparison of signatures (timing leak) |
| WS003 | high | Side effects before verification succeeds |
| WS004 | medium | No timestamp tolerance check where the scheme includes one |
| WS005 | medium | Secrets hard-coded or shared across environments/endpoints |
| WS006 | medium | Only one secret accepted (rotation requires downtime) |
| WS007 | low | Error responses reveal why verification failed in detail to callers |

## Scripts

```bash
python scripts/verify_signature.py --provider stripe --secret whsec_... --body raw.json --signature "t=...,v1=..." [--now TS] [--tolerance 300]
python scripts/verify_signature.py --provider github --secret S --body raw.json --signature sha256=...
python scripts/verify_signature.py --provider standard --secret whsec_... --body raw.json --id msg_1 --timestamp 1767225600 --sign
```
`--sign` prints the header value to use in tests. Save the raw body exactly (e.g. from the provider's dashboard or a
request capture) with no trailing newline changes. Exit codes: 0 valid (or signed), 1 invalid, 2 bad arguments.

## Output

Verification code for the stack and providers, raw-body setup, rotation approach, tests with known vectors, and review
findings (or a signing implementation for outgoing webhooks).

## Additional Resources

| File | Content |
|------|---------|
| [verification-code.md](references/verification-code.md) | Raw body per framework, verification snippets in Node, Python, Go, Java, debugging checklist |
| [signing-outgoing-webhooks.md](references/signing-outgoing-webhooks.md) | Standard Webhooks signing, secret management and rotation, delivery, retries and consumer docs |
