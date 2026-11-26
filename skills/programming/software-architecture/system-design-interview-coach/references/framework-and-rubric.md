# Framework and Rubric

## Clarifying questions to ask (pick what matters)

Who are the users and how many (DAU)? Core features for this session? Read/write ratio? Latency targets? Consistency
needs (can a user see stale data)? Availability target? Data retention? Global or single region? Mobile/web?

## Numbers to know

| Quantity | Approximate value |
|----------|------------------|
| Seconds per day | 86,400 (~10^5) |
| 1M requests/day | ~12 req/s average |
| L1 / main memory reference | ~1 ns / ~100 ns |
| SSD random read | ~16-100 µs |
| Round trip within a data centre | ~0.5 ms |
| Read 1 MB sequentially from memory / SSD / network (1 Gbps) | ~3-10 µs / ~50 µs-1 ms / ~10 ms |
| Cross-continent round trip | ~70-150 ms |
| One well-tuned server | ~10k-100k simple req/s; a few thousand DB queries/s |
| Redis node | ~100k+ ops/s |
| Kafka partition | ~10 MB/s write comfortably |
| Peak factor | 2-5x average (state your assumption) |

## Building blocks

Load balancers (L4/L7), CDN, API gateway, stateless services, caches (cache-aside, write-through, TTL, eviction), relational
DB (replication, read replicas, sharding), NoSQL (key-value, wide-column, document), search index, blob storage,
queues/streams, consistent hashing, leader election, rate limiting, ID generation, bloom filters, geohash/quadtree.

## Rubric (score 1-4 each)

| Dimension | 1 | 4 |
|-----------|---|---|
| Requirements | Starts drawing immediately | Crisp functional/non-functional list, scope agreed |
| Estimation | None | Numbers drive choices (shards, cache size, servers) |
| High-level design | Missing core components | Clean, complete, request walked end to end |
| Deep dive | Superficial | Detailed, correct, alternatives compared |
| Trade-offs | Single option, no reasoning | Explicit trade-offs tied to requirements |
| Reliability | Ignored | Failure modes, redundancy, degradation |
| Communication | Monologue or lost | Structured, checks in, adapts to hints |

## Feedback template

Score per dimension; 3 strengths with examples; 3 improvements with what to say instead; 1 drill (e.g. "do 5 estimates
in 3 minutes each").

## Study plan (4 weeks)

Week 1: framework + numbers + building blocks; Week 2: 4 classic questions; Week 3: 4 harder questions + deep dives;
Week 4: timed mocks, 2 per week minimum, review recordings.

## Sources

Alex Xu, *System Design Interview* vol. 1-2; Martin Kleppmann, *Designing Data-Intensive Applications*; Jeff Dean,
"Numbers Everyone Should Know"; donnemartin/system-design-primer.
