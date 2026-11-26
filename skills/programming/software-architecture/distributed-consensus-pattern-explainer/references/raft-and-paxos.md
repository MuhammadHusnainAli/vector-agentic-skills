# Raft and Paxos

## Raft in five rules

1. **Terms**: time is divided into numbered terms; each term has at most one leader.
2. **Election**: a follower that hears nothing for a randomised timeout (e.g. 150-300 ms) becomes a candidate, increments
   the term, votes for itself and requests votes. A node votes once per term, only for candidates whose log is at least
   as up to date as its own. Majority of votes -> leader.
3. **Replication**: clients send commands to the leader; it appends to its log and replicates via AppendEntries.
4. **Commit**: an entry is committed once stored on a majority (in the leader's current term); committed entries are
   applied to the state machine and never lost.
5. **Consistency check**: AppendEntries includes the previous entry's index and term; followers reject mismatches and the
   leader backs up until logs match, overwriting conflicting uncommitted entries.

## Scenario: leader partitioned away (5 nodes)

```
t0  A is leader (term 3). Network splits {A, B} | {C, D, E}.
t1  A keeps accepting writes but can't reach a majority -> nothing commits; clients time out.
t2  C times out, starts term 4, gets votes from D, E -> C is leader of the majority side; writes commit there.
t3  Partition heals. A sees term 4 > 3, steps down; its uncommitted entries are overwritten by C's log.
Result: no committed write lost, no two committed histories.
```

## Scenario: follower crash and recovery

Leader continues with the remaining majority; the recovered follower receives missing entries (or a snapshot) and catches
up. With 3 nodes and one down, the cluster has no spare tolerance until it returns.

## Paxos in brief

Single-decree Paxos agrees on one value in two phases: prepare/promise (a proposer with ballot n learns any value already
accepted by a majority) and accept/accepted (it proposes that value, or its own if none). Multi-Paxos runs many instances
with a stable leader skipping phase 1, which is what Raft structures more explicitly. Implementations: Chubby,
Spanner (Paxos groups), many databases.

## Consistency models (strong to weak)

| Model | Guarantee |
|-------|-----------|
| Linearizable | Every operation appears to take effect instantly between call and return; reads see the latest write |
| Sequential | All nodes see operations in the same order, consistent with each client's order |
| Causal | Causally related operations seen in order by everyone |
| Read-your-writes / monotonic reads | Per-client session guarantees |
| Eventual | Replicas converge if writes stop |

Consensus gives linearizable writes; linearizable reads need reading through the leader with a quorum check or leases
(etcd `--consistency=l`, Raft ReadIndex).

## 2PC vs consensus

2PC makes participants commit atomically but blocks if the coordinator fails after prepare (participants hold locks,
waiting). Consensus-replicated coordinators (Spanner, CockroachDB) make 2PC fault-tolerant. Across independent services,
prefer sagas.

## Sources

Diego Ongaro and John Ousterhout, "In Search of an Understandable Consensus Algorithm" (Raft, 2014) and raft.github.io
visualisation; Leslie Lamport, "Paxos Made Simple" (2001); Fischer, Lynch, Paterson, "Impossibility of Distributed
Consensus with One Faulty Process" (1985); Martin Kleppmann, *Designing Data-Intensive Applications*, chapters 8-9.
