# Estimation Method

## Assumptions first

| Assumption | Where to get it |
|------------|-----------------|
| DAU / MAU | Product plan, comparable products, current analytics |
| Actions per user per day | Analytics, product funnel |
| Object size | Schema (sum of fields + overhead), sample payloads |
| Peak factor | Traffic graphs (peak hour / average); 2-3x typical, 10x+ for events/launches |
| Retention | Legal/product requirements |
| Read/write ratio | Product behaviour (feeds: 100:1, logging: 1:10) |

## Worked example: URL shortener

Assumptions: 100M new URLs/month (3.3M/day), 100:1 reads, 500 B per record, 10-year retention, 3x replication.
```
python estimate.py --writes-per-day 3.3M --reads-per-day 330M --object-size 500B --retention-years 10
```
Results: ~38 writes/s avg (115 peak), ~3,800 reads/s avg (11,500 peak), 18 TB replicated over 10 years, 33 GB cache.
Implications: writes are trivial; reads fit a cache in front of a KV store; 18 TB needs a partitioned store but no
exotic tech; key space must hold 33 billion URLs over 10 years (see url-shortener-system-designer `id_space.py`).

## Worked example: chat

50M DAU, 40 messages sent per user per day, 200 B per message, each message delivered to 2 recipients on average:
writes 2B/day (23k/s avg, 70k/s peak at 3x) -> CE001: a partitioned, write-optimised store (Cassandra/ScyllaDB/DynamoDB);
storage 400 GB/day, 146 TB/year before replication.

## Worked example: photo sharing

10M DAU, 0.2 uploads/user/day at 2 MB, 50 views/user/day at 200 KB (resized): ingress 4 TB/day (~46 MB/s), egress
100 TB/day (~9.3 Gbit/s average, ~28 Gbit/s peak) -> CDN mandatory; storage ~1.5 PB/year before replication (~4.4 PB
with 3 copies) -> object storage with lifecycle tiers and erasure coding rather than full replicas.

## Sensitivity

Rerun with the uncertain assumptions at 0.5x and 3x. If a decision (shard or not, cache or not) changes within that
range, gather better data before committing, or choose the option that's cheap to change later.

## Presenting

Assumptions table, results table, 3-5 bullet implications. Round to 1-2 significant figures in prose.
