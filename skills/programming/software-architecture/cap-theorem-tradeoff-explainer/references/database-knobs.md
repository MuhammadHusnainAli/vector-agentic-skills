# Database Knobs

| Database | Knob | Effect |
|----------|------|--------|
| PostgreSQL | `synchronous_commit` + `synchronous_standby_names` | Sync replication (no loss on failover, higher latency) vs async (fast, may lose recent commits) |
| PostgreSQL/MySQL replicas | Read from primary vs replica | Replica reads may lag; route read-your-writes to primary |
| MySQL | semi-sync replication, Group Replication consistency levels (EVENTUAL, BEFORE, AFTER) | Trade commit latency for read consistency |
| Cassandra/ScyllaDB | Consistency level per query: ONE, QUORUM, LOCAL_QUORUM, ALL | R + W > N (e.g. QUORUM/QUORUM with RF=3) gives read-after-write; LOCAL_QUORUM avoids cross-region latency |
| DynamoDB | `ConsistentRead=true` (single region), transactions; global tables are multi-active with last-writer-wins (multi-region strong consistency option exists for some configurations) | Strong reads cost 2x RCU; cross-region conflicts resolved by LWW |
| Cosmos DB | Strong, bounded staleness, session, consistent prefix, eventual | Session is the common default (read-your-writes per session token) |
| MongoDB | writeConcern (`w: "majority"`), readConcern (`majority`, `linearizable`), causal sessions | Majority + majority gives durable, non-rolled-back reads |
| Redis | Async replication; `WAIT` for replica acks | Failover can lose acknowledged writes; not a system of record for strong needs |
| Spanner | External consistency by default; stale reads optional | Strong reads with TrueTime; bounded-staleness reads for latency |
| CockroachDB | Serializable by default; follower reads (`AS OF SYSTEM TIME`) | Strong default; opt into stale fast reads |
| etcd/ZooKeeper | Linearizable reads (etcd default) vs serializable (local) reads | Local reads faster but may be stale |

## Quorum math

N replicas, W write acks, R read replicas: overlap when R + W > N. Examples with N = 3: (W=2, R=2) strong-ish reads;
(W=1, R=1) fast, eventual; (W=3, R=1) fast reads, writes fail if any replica is down. Sloppy quorums and hinted handoff
(Dynamo-style) weaken the guarantee during failures.

## Multi-region writes

| Strategy | Conflicts | Latency |
|----------|-----------|---------|
| Single write region | None | Remote writes slow for far users |
| Partitioned ownership (home region per user/tenant) | None if routing is correct | Local for most users |
| Multi-active with LWW | Silent overwrites | Local |
| Multi-active with CRDTs / app merge | Resolved by design | Local |
| Consensus across regions (Spanner, CockroachDB) | None | Cross-region round trip per write |
