---
name: capacity-estimation-calculator
description: "Produce back-of-envelope capacity estimates that are fast, explicit about assumptions and good enough to choose an architecture: requests per second from users and actions, peak factors, read/write ratios, storage growth with retention and replication, ingress and egress bandwidth, cache size from the 80/20 rule and measured hot sets, server and shard counts, plus sanity checks against known hardware and service limits. Ships estimate.py, which turns DAU or per-day totals, object and response sizes, retention, replication and peak factor into average and peak rates, storage per day/year/retained, bandwidth, cache memory and app servers with formulas shown, and flags thresholds that change the design (write-heavy primaries, multi-TB data, CDN-scale egress, TB-scale caches). Reviews estimates for missing peak factors, mixed decimal/binary units, ignored replication and indexes, and false precision. Use when sizing a new system, a design document or an interview answer."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Capacity Estimation Calculator

An estimate exists to make a decision: one database or shards, a cache or not, a CDN or not, 4 servers or 400. It has to
be quick, show its assumptions, and land within a factor of two or three. Precision beyond that is false. Common mistakes
go the other way: forgetting the peak (traffic isn't flat), forgetting replication and indexes (storage triples), mixing
up megabits and megabytes. This skill structures the estimate, and `scripts/estimate.py` does the arithmetic with every
formula visible.

## Trigger Conditions

Activate this skill when the user:
- Sizes a new system or feature (traffic, storage, bandwidth, cache, servers)
- Writes the "scale" section of a design document or answers an interview question
- Sanity-checks a vendor quote or infrastructure plan

Where the system saturates: [scalability-bottleneck-analyzer](../scalability-bottleneck-analyzer/SKILL.md) (`queue_model.py`). API fleet at very high rps:
[rest-api-endpoint-designer](../../backend-apis/rest-api-endpoint-designer/SKILL.md) (`capacity_plan.py`). Interview practice: [system-design-interview-coach](../system-design-interview-coach/SKILL.md).

## Workflow

```
1. ASSUME    -> DAU, actions per user, object sizes, retention, peak factor; write them down (references/estimation-method.md)
2. COMPUTE   -> python scripts/estimate.py --dau ... --writes-per-user ... --reads-per-user ... --object-size ... --response-size ...
3. CHECK     -> compare with limits (one Postgres primary, Redis node, NIC, Kafka partition) (references/reference-numbers.md)
4. DECIDE    -> what the numbers imply: sharding, caching, CDN, async writes, storage tiering
5. RANGE     -> rerun with 0.5x and 3x assumptions; decisions that flip need better data
6. RECORD    -> assumptions + results in the design doc; revisit with real metrics
```

## Script Notes (estimate.py)

| Code | Meaning |
|------|---------|
| CE001 | Peak writes above 5,000/s: single relational primary at risk |
| CE002 | Retained data above 10 TB: partitioning, tiering, restore times |
| CE003 | Peak egress above 10 Gbit/s: CDN or edge cache |
| CE004 | Cache above 1 TB: measure the hot set or shard the cache |

## Scripts

```bash
python scripts/estimate.py --dau 100M --writes-per-user 2 --reads-per-user 100 --object-size 1KB --response-size 2KB
python scripts/estimate.py --writes-per-day 3.3M --reads-per-day 330M --object-size 500B --retention-years 10 --replication 3 --json
```
Counts take k/M/B suffixes; sizes take B/KB/MB/GB/TB (decimal) or KiB/MiB/GiB/TiB. Exit codes: 0 estimate, 2 bad arguments.

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| CA001 | high | Averages used for sizing without a peak factor |
| CA002 | medium | Replication, indexes, backups or metadata left out of storage |
| CA003 | medium | Bits/bytes or decimal/binary units mixed |
| CA004 | medium | Assumptions not written down or not ranged |
| CA005 | low | False precision (seven significant figures on guesses) |

## Output

Assumption table, computed estimates with formulas, implications for the design, sensitivity to key assumptions.

## Additional Resources

| File | Content |
|------|---------|
| [estimation-method.md](references/estimation-method.md) | Step-by-step method, assumption sources, worked examples (URL shortener, chat, photo sharing), sensitivity |
| [reference-numbers.md](references/reference-numbers.md) | Latency and throughput numbers, per-component limits, storage overheads, unit conversions, sources |
