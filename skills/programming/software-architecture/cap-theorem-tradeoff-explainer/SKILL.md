---
name: cap-theorem-tradeoff-explainer
description: "Explain CAP and PACELC accurately and turn them into concrete design decisions: what CAP actually states (linearizability vs availability during a network partition), common misreadings ('pick two', 'CA systems'), PACELC's latency vs consistency trade-off when there is no partition, the consistency spectrum (linearizable, sequential, causal, read-your-writes, monotonic, bounded staleness, eventual), how real databases position themselves and which knobs move them (Postgres/MySQL replication modes, Cassandra/Dynamo quorum levels, DynamoDB and Cosmos DB consistency options, MongoDB read/write concerns, Spanner, CockroachDB), per-operation choices within one system, and user-facing consequences of each choice. Includes partition walk-throughs and a decision guide by use case. Reviews designs for stale reads where linearizability is needed and multi-region writes without conflict resolution. Use when reasoning about consistency and availability in distributed data."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# CAP Theorem Trade-off Explainer

CAP is quoted far more than it's understood. It doesn't say "pick two of three". It says that when the network partitions,
a replicated system must either refuse some requests (to stay linearizable) or answer them with possibly stale or
conflicting data (to stay available). Partitions are rare. PACELC adds the trade-off you face every day: even without a
partition, stronger consistency costs latency. Real databases expose knobs for this per operation. This skill explains
both precisely, walks through what happens during a partition, and maps each operation in a design to the consistency it
actually needs.

## Trigger Conditions

Activate this skill when the user:
- Asks about CAP, PACELC, consistency models or eventual consistency
- Chooses consistency settings (quorums, read/write concerns, replication modes, multi-region)
- Designs multi-region or offline-capable data

Consensus internals: [distributed-consensus-pattern-explainer](../distributed-consensus-pattern-explainer/SKILL.md). Broader trade-off analysis: [architecture-tradeoff-analyzer](../architecture-tradeoff-analyzer/SKILL.md).

## CAP and PACELC in One Table

| Situation | Choice | Meaning for users |
|-----------|--------|-------------------|
| Partition (P) | Consistency (C) | Some requests fail or wait (minority side can't serve writes/strong reads) |
| Partition (P) | Availability (A) | Everyone gets answers; some are stale or conflict and must be reconciled |
| Else (E), normal operation | Latency (L) | Fast local reads/writes, possibly stale |
| Else (E), normal operation | Consistency (C) | Coordination on every operation (quorums, leader round trips, cross-region latency) |

PA/EL: Cassandra/Dynamo-style defaults, DynamoDB eventual reads. PC/EC: Spanner, CockroachDB, etcd, single-leader SQL
with synchronous replication. Many systems are tunable per request.

## Workflow

```
1. OPERATIONS -> list reads/writes per flow (place order, show balance, update profile, show feed)
2. NEEDS     -> per operation: what breaks if stale or lost? (references/consistency-models.md)
3. MODEL     -> weakest model that's still correct: linearizable, read-your-writes, causal, bounded, eventual
4. SETTINGS  -> map to database knobs (references/database-knobs.md); quorum math R + W > N for overlap
5. PARTITION -> walk through a partition and a region loss: what each user sees
6. UX        -> design for staleness (pending states, versions, conflict UI) where you chose availability
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| CP001 | high | Linearizable needs (uniqueness, balances, inventory) served by eventually consistent reads |
| CP002 | high | Multi-region/multi-leader writes without a conflict resolution strategy |
| CP003 | medium | Quorum settings without overlap (R + W <= N) where read-after-write is assumed |
| CP004 | medium | "We chose AP/CP" with no description of user-visible behaviour during partitions |
| CP005 | low | Strong consistency everywhere, paying latency where staleness is harmless |

## Output

Per-operation consistency requirements, chosen settings per database, partition and region-failure walk-throughs, UX
handling of staleness and conflicts, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [consistency-models.md](references/consistency-models.md) | Models with examples, misreadings of CAP, partition walk-throughs, decision guide by use case, sources |
| [database-knobs.md](references/database-knobs.md) | Consistency settings in PostgreSQL, MySQL, Cassandra, DynamoDB, Cosmos DB, MongoDB, Redis, Spanner, CockroachDB |
