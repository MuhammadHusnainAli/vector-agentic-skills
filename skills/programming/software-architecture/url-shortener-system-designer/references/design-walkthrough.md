# Design Walkthrough

## Estimates (example)

100M new links/month (3.3M/day, ~38/s avg, ~115/s peak), 100:1 reads (~3,800/s avg, ~11,500/s peak), 10-year lifetime
= 12B links (36.5B if 10M/day). 500 B per record -> 6 TB over 10 years before replication. A cache of the hottest 20% of
a day's reads fits in tens of GB.

`python id_space.py --ids 12B`: counter IDs need 6 base62 characters (62^6 = 5.7e10); random IDs with a uniqueness check
need 7; private links need 9.

## API

```
POST /links            {"url": "...", "alias": "optional", "expiresAt": "optional"} -> 201 {"key": "aZ3k9Qx", "shortUrl": "..."}
GET  /{key}            -> 302 Location: <long url>   (404 unknown, 410 expired)
GET  /links/{key}/stats
DELETE /links/{key}
```

## Data model

```
links: key (PK), long_url, owner_id, created_at, expires_at, status (active|disabled), url_hash (for dedupe)
```
KV store (DynamoDB, Cassandra, Bigtable) or PostgreSQL partitioned by key hash. Secondary index on owner for "my links".

## ID generation: counter ranges + base62

```python
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
def base62(n: int) -> str:
    s = ""
    while True:
        n, r = divmod(n, 62)
        s = ALPHABET[r] + s
        if n == 0:
            return s

class RangeAllocator:          # each node leases a block, e.g. UPDATE counters SET next = next + 1000000 RETURNING next
    def next_id(self) -> int: ...
```
To avoid enumerable keys, pass the integer through a keyed bijection (e.g. a Feistel network over the ID space) before
encoding: unique, not sequential-looking.

## Random IDs

Generate with a CSPRNG (`secrets.choice`), insert with a unique constraint, retry on conflict. At 1% fill the retry rate
is 1%: cheap.

## Redirect path

```
client -> CDN/edge (cache 302 for popular keys briefly, or edge KV) -> redirect service -> Redis (key -> url) -> DB on miss
```
- 302 (or 307) keeps every click visible to you; 301 is cached by browsers permanently (fewer requests, lost analytics,
  can't change the target).
- Cache negative lookups briefly to protect the DB from scans.
- Target p99 < 20 ms at origin; most hits served from cache.

## Multi-region

Writes to a home region (or globally unique ID ranges per region); replicate links asynchronously to all regions; reads
served locally. Newly created links may need read-your-writes: redirect service falls back to the home region on miss.
