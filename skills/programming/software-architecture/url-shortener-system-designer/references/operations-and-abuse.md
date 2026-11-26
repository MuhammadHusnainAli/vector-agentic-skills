# Operations and Abuse

## Analytics

Redirect service emits a click event (key, timestamp, referrer, country from IP, user agent) to a queue/stream without
waiting (fire-and-forget with a local buffer). Stream processing aggregates per key/day; raw events land in a warehouse.
Respect privacy: truncate IPs, honour consent rules.

## Abuse prevention

| Threat | Control |
|--------|---------|
| Phishing/malware targets | Check URLs against Google Safe Browsing/Web Risk at creation and periodically; block known bad domains |
| Spam link creation | Rate limits per account/IP, captcha for anonymous use, account reputation |
| Redirect chains to hide targets | Resolve and inspect final destinations |
| Enumeration of private links | Longer random keys (id_space.py ID003), optional access controls |
| Takedown requests | Disable flow (status=disabled -> interstitial/410), audit log |

Interstitial preview pages for suspicious or new links reduce harm.

## Custom aliases

Same key space as generated IDs: reserve a namespace (e.g. generated keys never contain `-`; aliases must), validate
against reserved words and profanity lists, uniqueness via the same constraint.

## Expiry and cleanup

`expires_at` checked on redirect (410 Gone); background job or TTL feature (DynamoDB TTL) deletes expired rows; never reuse
keys of deleted links if old links may still be in circulation.

## Monitoring

Redirect latency p50/p99, cache hit rate, 404 rate (scans), creation rate per account, blocked URL rate, click pipeline lag.

## Sources

Alex Xu, *System Design Interview*, chapter "Design a URL Shortener"; Google Safe Browsing / Web Risk API documentation;
RFC 9110 (301/302/307/308 semantics).
