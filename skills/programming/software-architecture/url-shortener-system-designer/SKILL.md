---
name: url-shortener-system-designer
description: "Design a URL shortener (TinyURL/bit.ly-style) end to end, as a real system or an interview answer: requirements and scale estimates, ID generation strategies (counter with base62 encoding, ranges handed out per node, Snowflake-style IDs, random IDs with uniqueness checks, hashing with collision handling) and their trade-offs for length, predictability and coordination, data model and storage choice, the redirect path (301 vs 302, caching at CDN and Redis, p99 targets), custom aliases, expiry, analytics without slowing redirects, abuse prevention (malware, phishing, rate limits), multi-region and failure handling. Ships id_space.py, which computes key space, birthday-collision probability, retry rates, guessability and exhaustion time for any alphabet and length, and recommends the shortest safe length per generation strategy. Reviews designs for unchecked hash truncation, too-short IDs and analytics on the redirect path. Use when designing a URL shortener or any short-ID system."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# URL Shortener System Designer

A URL shortener looks trivial: map a short key to a long URL. The design decisions live in the details. How long must the
key be to last ten years? Who hands out the next ID when there are fifty write nodes? Should a redirect be 301 (cached
forever by browsers, analytics lost) or 302? How do you stop it becoming a phishing service? This skill designs the
system around a read path that serves hundreds of thousands of redirects per second from cache, an ID strategy sized
with `scripts/id_space.py`, and analytics and abuse controls that stay off the hot path.

## Trigger Conditions

Activate this skill when the user:
- Designs a URL shortener, short link service, invite codes, share links or any short-ID scheme
- Answers the URL shortener system design interview question
- Chooses ID length, alphabet and generation strategy

Capacity numbers: [capacity-estimation-calculator](../capacity-estimation-calculator/SKILL.md) (`estimate.py`). Interview framing: [system-design-interview-coach](../system-design-interview-coach/SKILL.md).

## ID Strategies

| Strategy | Length (base62, 36.5B IDs) | Coordination | Predictable? | Notes |
|----------|----------------------------|--------------|--------------|-------|
| Global counter -> base62 | 6-7 | Central counter (DB sequence, Redis INCR) | Yes (enumerable, reveals volume) | Simple; obfuscate with a bijective shuffle if needed |
| Counter ranges per node | 6-7 | Range allocation only (e.g. blocks of 1M from ZooKeeper/DB) | Partly | Scales writes, no per-request coordination |
| Snowflake-style 64-bit | 11 | Node IDs + clock | Time-ordered | Longer keys |
| Random + uniqueness check | 8 | None (DB unique constraint) | No | Retry on collision; retry rate from id_space.py |
| Hash(long URL) truncated | 7-8 | None | No | Same URL -> same key (dedupe), but collisions need handling |

## Workflow

```
1. REQUIRE   -> shorten, redirect, custom alias, expiry, analytics; scale (e.g. 100M new/month, 100:1 reads)
2. ESTIMATE  -> estimate.py for rps/storage; id_space.py --ids <lifetime total> for key length (references/design-walkthrough.md)
3. IDS       -> strategy from the table; alphabet (base62, or base58 to avoid look-alikes)
4. STORE     -> key -> {long_url, owner, created, expires}; KV store or partitioned SQL; cache in front
5. REDIRECT  -> CDN/edge + Redis cache, 302 (or 301 with analytics trade-off), p99 < 20 ms at origin
6. ANALYTICS -> async click events (queue/stream) -> aggregation; never block the redirect
7. ABUSE     -> URL scanning (Safe Browsing), rate limits per user/IP, takedown flow, preview pages (references/operations-and-abuse.md)
```

## Script Findings (id_space.py)

| Code | Severity | Meaning |
|------|----------|---------|
| ID001 | warning | Length can't hold the lifetime number of IDs |
| ID002 | warning | Random IDs at this length will collide: uniqueness check and retry required |
| ID003 | warning | Live IDs are guessable at this length (private links enumerable) |

## Scripts

```bash
python scripts/id_space.py --ids 36.5B                                   # table of lengths, base62
python scripts/id_space.py --ids 36.5B --per-day 10M --length 7 --alphabet base58
python scripts/id_space.py --ids 1M --alphabet hex --length 8 --json
```
Exit codes: 0 no warnings, 1 warnings for `--length`, 2 bad arguments.

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| US001 | high | Truncated hashes or random IDs without a uniqueness check |
| US002 | high | Analytics or DB writes on the redirect path |
| US003 | medium | Key length not sized for the lifetime ID count |
| US004 | medium | Sequential IDs where enumeration or volume leakage matters |
| US005 | medium | No malware/phishing scanning or rate limits on creation |
| US006 | low | 301 chosen without accepting lost analytics and sticky browser caches |

## Output

Requirements and estimates, ID strategy with length justification, data model, read/write paths, caching, analytics
pipeline, abuse controls, failure handling and multi-region plan.

## Additional Resources

| File | Content |
|------|---------|
| [design-walkthrough.md](references/design-walkthrough.md) | Estimates, API, data model, ID generation code, redirect path, caching, 301 vs 302, multi-region |
| [operations-and-abuse.md](references/operations-and-abuse.md) | Analytics pipeline, abuse prevention, custom aliases, expiry and cleanup, monitoring, sources |
