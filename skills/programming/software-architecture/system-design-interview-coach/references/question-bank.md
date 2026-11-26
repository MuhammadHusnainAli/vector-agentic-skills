# Question Bank

| Question | Core ideas | Deep-dive follow-ups | Common mistakes |
|----------|-----------|----------------------|-----------------|
| URL shortener | Key generation (counter + base62, pre-generated keys), KV store, cache for hot links, 301 vs 302 | Key length vs collisions (id_space.py), analytics without slowing redirects, custom aliases, abuse | Hashing long URLs without collision handling |
| Rate limiter | Token bucket/sliding window, Redis with Lua, per-key limits, headers | Distributed accuracy vs latency, multi-region, fail open/closed (limiter_sim.py) | Fixed window bursts at boundaries |
| News feed | Fan-out on write vs read, hybrid for celebrities, ranking, cache of feed IDs | Celebrity problem, pagination, freshness | Fan-out on write for users with 50M followers |
| Chat (1:1 and groups) | WebSockets, message store per conversation, sequence numbers, presence, push | Ordering, delivery receipts, offline sync, large groups | Ordering by client timestamps |
| Notification system | Queue per channel, templates, preferences, rate limits, retries, idempotency | Provider failover, dedupe, priority | Sending synchronously in the request |
| Web crawler | Frontier with politeness per host, dedupe (URL + content hash), robots.txt, distributed workers | Traps, freshness scheduling, DNS caching | No politeness, infinite loops |
| Typeahead | Trie or prefix index, top-k per prefix precomputed, cache at edge | Updating counts, personalisation, multi-language | Querying the DB per keystroke |
| Ride sharing | Location updates (geohash/H3), matching service, trips state machine | Hot areas, surge, consistency of driver assignment | Storing every location update in SQL |
| Payment system | Idempotency keys, ledger (double entry), PSP integration, reconciliation | Exactly-once effects, retries, refunds | Floats for money, no idempotency |
| Video streaming | Upload pipeline, transcoding to ABR ladders, CDN, metadata DB | Popular content caching, cost, live vs VOD | Serving video from app servers |
| Distributed KV store | Consistent hashing, replication factor, quorum (R+W>N), vector clocks/LWW, hinted handoff | Consistency levels, node failure, rebalancing | Ignoring conflict resolution |
| Distributed job scheduler | Durable queue, leases/heartbeats, retries, exactly-once effects via idempotency | Cron at scale, sharding the scheduler | Single scheduler node |

## Interviewer follow-ups to practise

- "What's the bottleneck at 10x traffic?"
- "This node dies mid-request. What does the user see?"
- "How do you deploy a schema change here?"
- "How would you know this is broken in production?"
- "Make it multi-region. What changes?"
- "Your manager says the budget is halved. What do you cut?"
