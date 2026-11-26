# Verification Code

## Generic HMAC with timestamp (Node)

```js
import crypto from "node:crypto";
export function verifyStripeLike(rawBody, header, secret, toleranceSec = 300) {
  const parts = Object.fromEntries(header.split(",").map((p) => p.split("=")).filter((p) => p.length === 2));
  const sigs = header.split(",").filter((p) => p.startsWith("v1=")).map((p) => p.slice(3));
  const t = Number(parts.t);
  if (!Number.isFinite(t) || Math.abs(Date.now() / 1000 - t) > toleranceSec) return false;
  const expected = crypto.createHmac("sha256", secret).update(`${t}.`).update(rawBody).digest();     // rawBody: Buffer
  return sigs.some((s) => {
    const got = Buffer.from(s, "hex");
    return got.length === expected.length && crypto.timingSafeEqual(got, expected);
  });
}
```
Prefer the provider SDK where one exists: `stripe.webhooks.constructEvent`, `@octokit/webhooks` `verify`,
`@slack/bolt` (built in), `svix` / `standardwebhooks` `Webhook.verify`.

## Python

```python
import hmac, hashlib, time
def verify_github(raw: bytes, header: str, secret: str) -> bool:
    expected = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header)

def verify_slack(raw: bytes, ts: str, header: str, secret: str, tolerance=300) -> bool:
    if abs(time.time() - int(ts)) > tolerance: return False
    base = b"v0:" + ts.encode() + b":" + raw
    return hmac.compare_digest("v0=" + hmac.new(secret.encode(), base, hashlib.sha256).hexdigest(), header)
```

## Go

```go
func VerifyGitHub(raw []byte, header, secret string) bool {
    m := hmac.New(sha256.New, []byte(secret)); m.Write(raw)
    expected := "sha256=" + hex.EncodeToString(m.Sum(nil))
    return hmac.Equal([]byte(expected), []byte(header))
}
```

## Java

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secret.getBytes(UTF_8), "HmacSHA256"));
byte[] expected = mac.doFinal(rawBody);
boolean ok = MessageDigest.isEqual(expected, HexFormat.of().parseHex(headerHex));
```

## Raw body

| Framework | Get raw bytes |
|-----------|---------------|
| Express | `express.raw({ type: "*/*" })` on the webhook route only |
| Next.js (App Router) | `await req.text()` / `arrayBuffer()` before parsing |
| FastAPI | `await request.body()` |
| Django | `request.body` |
| Flask | `request.get_data()` |
| Spring | `@RequestBody byte[]` |
| ASP.NET Core | `EnableBuffering()` then read `Request.Body` |
| Go | `io.ReadAll(r.Body)` with `http.MaxBytesReader` |

## Debugging a mismatch

1. Capture the exact raw body bytes and headers (log them in a test environment only).
2. Run `verify_signature.py` with the same secret: VALID means your server code mangles the body or headers; INVALID
   means the secret or scheme is wrong.
3. Check: right secret for this endpoint and mode (test vs live), encoding (hex vs base64), whitespace/newlines added by
   middleware or proxies, charset conversion, compressed bodies (verify after decompression only if the provider signs the
   decompressed body), header names lower-cased by proxies.
