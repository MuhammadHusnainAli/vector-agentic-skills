# Consistency Models

## Models (strongest first)

| Model | Guarantee | Example need |
|-------|-----------|--------------|
| Linearizable | Behaves like one copy; reads see the latest completed write | Unique usernames, account balance checks, leader election, inventory decrement |
| Sequential | One global order, consistent with each client's order | Replicated logs |
| Causal | Effects never seen before their causes | Comments appear after the post they reply to |
| Read-your-writes | A client sees its own writes | User updates profile and reloads the page |
| Monotonic reads | No going back in time for one client | Feed doesn't lose items on refresh |
| Bounded staleness | At most T seconds or K versions behind | Dashboards, prices with tolerance |
| Eventual | Converges if writes stop | Like counts, view counts, recommendations |

## Misreadings

- "Pick two of three": partitions aren't optional in distributed systems; the real choice is C or A when one happens.
- "CA system": only meaningful for a single node; any replicated system must handle partitions.
- "Eventual consistency means no guarantees": session guarantees (read-your-writes, monotonic) are cheap and remove most
  user-visible weirdness.
- CAP's C is linearizability, not ACID's C (invariants).

## Partition walk-through (3 replicas, majority quorum)

```
Normal: writes go to leader in AZ-a, replicated to b and c; commit on 2 of 3.
Partition isolates AZ-a: leader can't reach a majority -> its writes fail (C chosen); b and c elect a new leader.
Clients connected to AZ-a: errors until they reconnect to the new leader. No data lost, no conflicts.
AP alternative (leaderless, W=1): all replicas accept writes; after healing, conflicting writes need resolution (LWW,
version vectors, CRDTs); some updates may be silently lost under last-write-wins.
```

## Decision guide

| Use case | Typical choice |
|----------|----------------|
| Payments, ledgers, inventory reservation | Linearizable writes (single leader / consensus); fail closed on partition |
| User profile, settings | Read-your-writes (sticky reads to leader for a few seconds after writing) |
| Social feed, likes, counters | Eventual with monotonic reads; CRDT counters |
| Shopping cart | Available writes with merge (Dynamo paper's classic example) |
| Global configuration | Linearizable store (etcd/Consul/Spanner), cached reads |
| Analytics dashboards | Bounded staleness |

## Sources

Eric Brewer, "CAP Twelve Years Later" (2012); Seth Gilbert and Nancy Lynch, CAP proof (2002); Daniel Abadi, PACELC (2012);
Martin Kleppmann, "Please stop calling databases CP or AP" and *Designing Data-Intensive Applications* ch. 9; Doug Terry,
"Replicated Data Consistency Explained Through Baseball" (2013); Jepsen analyses (jepsen.io).
