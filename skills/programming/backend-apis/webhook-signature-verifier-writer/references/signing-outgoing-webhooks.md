# Signing Outgoing Webhooks

Follow the Standard Webhooks specification so customers can use existing libraries.

## Headers

```
webhook-id: msg_2KWPBgLlAfxdpx2AI54pPJ85f4W     (unique per message; same on retries)
webhook-timestamp: 1767225600                     (seconds)
webhook-signature: v1,<base64 HMAC-SHA256(key, "{id}.{timestamp}.{body}")>
```
- Secret format `whsec_<base64 of 24-64 random bytes>`; the key is the decoded bytes.
- During rotation, send signatures for both secrets separated by spaces: `v1,<sig-new> v1,<sig-old>`.
- Asymmetric option: `v1a,<base64 Ed25519 signature>` with `whpk_`/`whsk_` keys when consumers shouldn't hold a secret
  that can also sign.

## Sending

```python
def sign(secret: str, msg_id: str, ts: int, body: bytes) -> str:
    key = base64.b64decode(secret.removeprefix("whsec_"))
    mac = hmac.new(key, f"{msg_id}.{ts}.".encode() + body, hashlib.sha256).digest()
    return "v1," + base64.b64encode(mac).decode()
```
Sign the exact bytes you send; serialise once.

## Delivery

- Queue deliveries (never send inside the request that caused the event).
- Timeout per attempt (e.g. 10-15 s); retry with exponential backoff and jitter over hours to days
  (e.g. 5 s, 5 min, 30 min, 2 h, 5 h, 10 h...), disable endpoints after sustained failure with notification.
- Treat 2xx as success; 410 Gone as "unsubscribe"; everything else retried.
- Per-endpoint concurrency limits so one slow customer endpoint doesn't block others.
- Payloads: thin events (`{type, id, data: {object id, minimal fields}}`) or full objects; include an event type version.

## Customer-facing features

- Secret rotation in the dashboard with overlap period.
- Delivery log with request/response, manual retry, replay of a time range.
- Test events and documentation with verification snippets for popular languages and the Standard Webhooks libraries.
- Published IP ranges (optional extra protection for customers).

## Secret management

Secrets per endpoint (not per account), stored encrypted, shown once at creation; never logged; rotation without downtime.
