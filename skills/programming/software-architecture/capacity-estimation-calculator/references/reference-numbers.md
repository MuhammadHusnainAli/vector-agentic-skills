# Reference Numbers

## Conversions

| | |
|---|---|
| Seconds per day | 86,400 (~10^5) |
| 1M per day | ~11.6 per second |
| 1B per day | ~11,600 per second |
| 1 Gbit/s | 125 MB/s |
| 1 TB/day | ~11.6 MB/s ~ 93 Mbit/s |
| KB vs KiB | 1,000 vs 1,024 bytes (2.4% difference; 10% at TB vs TiB) |

## Component rules of thumb (order of magnitude; benchmark your own)

| Component | Capacity |
|-----------|----------|
| App server (simple JSON API, async runtime) | 5k-50k req/s per instance |
| PostgreSQL/MySQL primary | Thousands to tens of thousands of simple writes/s; far more reads with caching and replicas |
| Redis node | 100k-1M simple ops/s (pipelining), memory-bound |
| Kafka partition | ~10 MB/s writes comfortably; clusters to GB/s |
| Cassandra/ScyllaDB node | Tens of thousands of writes/s per node |
| DynamoDB partition | 1,000 WCU / 3,000 RCU per partition (scales by partitioning) |
| S3 prefix | 3,500 writes/s and 5,500 reads/s per prefix (scales with prefixes) |
| NIC | 10-100 Gbit/s per instance class |

## Storage overheads

| Factor | Typical |
|--------|---------|
| Indexes | +20-100% of table size |
| Replication | 2-3x |
| Backups/snapshots | +1x or more depending on retention |
| Row/record overhead | Tens of bytes per row (PostgreSQL ~24 B header + alignment) |
| Compression | 2-5x reduction for text/logs (columnar stores more) |

## Latency reference

Memory ~100 ns; SSD random read ~0.1 ms; same-DC round trip ~0.5 ms; same-region cross-AZ ~1-2 ms; cross-continent
70-150 ms.

## Sources

Jeff Dean, "Numbers Everyone Should Know" (and updated "latency numbers every programmer should know"); Martin Kleppmann,
*Designing Data-Intensive Applications*; AWS service quotas documentation; Alex Xu, *System Design Interview* (estimation
chapter).
