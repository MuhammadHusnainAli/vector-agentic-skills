# Locks, Leases and Clocks

## Use an existing primitive

| Need | Primitive |
|------|-----------|
| Leader election among service instances | etcd election API / lease + key, ZooKeeper ephemeral sequential nodes, Kubernetes Lease objects (client-go leaderelection), Consul sessions |
| Mutual exclusion for a job | Database row lock (`SELECT ... FOR UPDATE SKIP LOCKED`), PostgreSQL advisory locks, etcd lock |
| One scheduler instance | Kubernetes CronJob with `concurrencyPolicy: Forbid`, or leader election |
| Unique assignment of work | Queue with visibility timeouts/consumer groups (no lock needed) |

## Fencing tokens

A lease-based lock can be held by two clients at once from their own point of view: client 1 pauses (GC, VM migration)
past its lease, client 2 acquires the lock, client 1 resumes and writes.

```
lock service issues a monotonically increasing token with each grant: client1 gets 33, client2 gets 34
storage rejects writes with token < highest token seen: client1's late write (33) is rejected after client2's (34)
```
etcd: use the lease's revision/`mod_revision` as the token; ZooKeeper: the zxid or sequential node number. If the
protected resource can't check tokens, the lock is only an efficiency optimisation, not a correctness guarantee.

## Redis locks

Single-instance `SET key value NX PX ttl` with a random value and compare-and-delete is fine for efficiency (avoid
duplicate work). For correctness-critical mutual exclusion, Redlock's safety depends on timing assumptions; use a
consensus-backed store with fencing (Kleppmann vs Sanfilippo debate, 2016).

## Leases and timeouts

- Lease TTL > expected pause + renewal interval; renew at ~1/3 of TTL.
- Holder must stop acting before the lease expires by its own clock (with a safety margin for clock drift).
- Timeouts are guesses: a slow node looks dead. Design so a wrongly suspected node can't cause harm (fencing).

## Clocks

| Clock | Use | Caveat |
|-------|-----|--------|
| Wall clock (NTP) | Timestamps for humans | Jumps backwards, skew of ms to seconds |
| Monotonic clock | Measuring durations, lease timers locally | Not comparable across machines |
| Lamport / vector clocks | Ordering and causality | No relation to real time |
| Hybrid logical clocks | Causality + near-real time (CockroachDB) | Bounded skew assumption |
| TrueTime (Spanner) | Global ordering with uncertainty intervals | Requires special infrastructure |

Never order distributed events by wall-clock timestamps for correctness ("last write wins" with skewed clocks loses data).

## Production checklist

- [ ] Odd number of members (3 or 5) spread across failure domains (AZs)
- [ ] Election timeout well above network round trip; heartbeat interval ~1/10 of it
- [ ] Disk fsync latency monitored (slow disks cause elections in etcd)
- [ ] Fencing on every resource protected by a lock
- [ ] Alarms on leader changes, quorum loss, proposal failures
- [ ] Tested: kill leader, partition minority/majority, pause a process (SIGSTOP), skew a clock (Jepsen-style)
