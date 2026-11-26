# Consistency Techniques

## Why replicas lag

Asynchronous replication applies changes after the primary commits. Typical lag is milliseconds; spikes come from large
transactions, bulk updates, DDL, replica I/O or CPU saturation, long queries on the replica conflicting with replay
(PostgreSQL `max_standby_streaming_delay`), and network issues.

## Read-your-writes

| Technique | How | Trade-off |
|-----------|-----|-----------|
| Sticky primary window | After a write, mark the session (cookie/header/user cache key) to read from the primary for N seconds (N > typical p99 lag, e.g. 2-5 s) | Simple; more primary load right after writes |
| LSN/GTID token | After a write, return the commit position (PostgreSQL `pg_current_wal_lsn()`, MySQL GTID); subsequent reads choose a replica whose replayed position is >= the token, or wait briefly, else primary | Precise; needs plumbing |
| Causal session token | Client carries a token (cookie/header) across requests and services | Works across services and devices of one session |
| Write-through to cache | The written value is cached; reads hit the cache | Only for those keys |

PostgreSQL check on a replica: `SELECT pg_last_wal_replay_lsn() >= '<token>'::pg_lsn`.
MySQL: `SELECT WAIT_FOR_EXECUTED_GTID_SET('<gtid_set>', 0.05)` (wait up to 50 ms).
Aurora: reader endpoints have low lag but aren't strongly consistent; Aurora MySQL offers read-after-write consistency
for some configurations via global/session consistency settings.

## Monotonic reads

A user moving between replicas with different lag can see data go "backwards". Pin a session to one replica (hash of
session ID) or use position tokens.

## Lag limits and fallback

- Exclude replicas whose lag exceeds the class limit (e.g. 1 s for user-facing, 60 s for reports).
- If all replicas lag, fall back to the primary with a concurrency budget; otherwise shed reports first.
- Measure lag from the database (`pg_stat_replication`, `replay_lag`; `SHOW REPLICA STATUS` `Seconds_Behind_Source`, or
  heartbeat tables for accuracy).

## Cross-region replicas

Lag of tens to hundreds of milliseconds plus WAN issues. Serve local reads that tolerate it; route writes and
read-your-writes reads to the primary region (or use databases designed for multi-region writes).
