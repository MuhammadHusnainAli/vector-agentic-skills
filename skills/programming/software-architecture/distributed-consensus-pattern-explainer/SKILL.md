---
name: distributed-consensus-pattern-explainer
description: "Explain distributed consensus and coordination clearly and apply it correctly: why consensus is hard (FLP, partitions, partial failure), Raft (leader election, log replication, terms, commit rules, membership changes) and Paxos/Multi-Paxos in plain language, quorums and majority math, leader election and leases with fencing tokens, distributed locks and why Redis-based locks need care, two-phase commit versus sagas, linearizability vs sequential vs eventual consistency, clocks (physical, logical, hybrid, TrueTime), and which systems already solve this (etcd, ZooKeeper, Consul, Spanner, CockroachDB, Kafka KRaft). Walks through failure scenarios step by step and gives guidance on when to use an existing coordination service instead of building one. Reviews designs for locks without fencing, even-sized clusters, split-brain risks, timeouts treated as failure detection truth, and homegrown consensus. Use when learning, explaining or applying consensus, leader election or distributed locking."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Distributed Consensus Pattern Explainer

Consensus is how a set of machines agrees on a value, such as who the leader is, what the next log entry is, or who holds
a lock, despite crashes, slow networks and partitions. It's behind every replicated database, Kubernetes (etcd) and Kafka
(KRaft). It's also where intuition fails: a lock holder paused by garbage collection still believes it holds the lock
after its lease expired, and a 4-node cluster tolerates no more failures than a 3-node one. This skill explains the
algorithms through concrete failure scenarios and applies them via proven coordination services rather than homegrown
protocols.

## Trigger Conditions

Activate this skill when the user:
- Wants Raft, Paxos, quorums or consistency models explained
- Implements leader election, distributed locks, or exactly-one-worker scheduling
- Chooses cluster sizes or reasons about split brain and partitions
- Compares 2PC, sagas and consensus-based databases

Cross-service transactions: [saga-pattern-designer](../saga-pattern-designer/SKILL.md). Consistency trade-offs: [cap-theorem-tradeoff-explainer](../cap-theorem-tradeoff-explainer/SKILL.md).

## Quorum Math

| Nodes (N) | Majority | Failures tolerated | Note |
|-----------|----------|--------------------|------|
| 1 | 1 | 0 | No fault tolerance |
| 3 | 2 | 1 | Common default |
| 4 | 3 | 1 | Same tolerance as 3, more cost: avoid even sizes |
| 5 | 3 | 2 | Production standard for critical clusters |
| 7 | 4 | 3 | Slower writes; rarely needed |

Tolerated failures f = floor((N - 1) / 2). Majorities always overlap, so two leaders can't both get a quorum in the same term.

## Workflow

```
1. PROBLEM   -> what must be agreed (leader, config, lock, log order) and the cost of disagreement
2. EXISTING  -> can etcd/ZooKeeper/Consul/DB constraints/a consensus database do it? (almost always yes)
3. EXPLAIN   -> algorithm via scenario walkthroughs (references/raft-and-paxos.md)
4. FAILURES  -> crash, partition, GC pause, clock skew; show what each node believes
5. SAFETY    -> fencing tokens, leases shorter than timeouts, idempotent side effects (references/locks-leases-clocks.md)
6. SIZE      -> odd cluster, placement across failure domains, latency budget for quorum writes
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| DC001 | high | Distributed lock protecting a resource without fencing tokens |
| DC002 | high | Homegrown consensus/election protocol |
| DC003 | high | Split-brain possible (two primaries after partition, no quorum requirement) |
| DC004 | medium | Even-sized consensus clusters, or all members in one failure domain |
| DC005 | medium | Correctness depends on synchronised wall clocks |
| DC006 | medium | 2PC across services without a recovery plan for coordinator failure |

## Output

Plain-language explanation with scenario walkthroughs, the right coordination primitive for the problem, configuration
(cluster size, timeouts, placement), safety measures and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [raft-and-paxos.md](references/raft-and-paxos.md) | Raft step by step with failure scenarios, Paxos in brief, consistency models, 2PC vs consensus, sources |
| [locks-leases-clocks.md](references/locks-leases-clocks.md) | Leader election and locks with etcd/ZooKeeper/Postgres, fencing tokens, leases, clocks, production checklist |
