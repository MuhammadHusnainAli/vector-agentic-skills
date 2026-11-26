# Event Sourcing Design

## Decide / evolve (TypeScript)

```ts
type Event = { type: "Opened"; id: string; owner: string } | { type: "Deposited"; amount: number } | { type: "Withdrawn"; amount: number };
type State = { exists: boolean; balance: number };
const initial: State = { exists: false, balance: 0 };

export const evolve = (s: State, e: Event): State => {
  switch (e.type) {
    case "Opened": return { exists: true, balance: 0 };
    case "Deposited": return { ...s, balance: s.balance + e.amount };
    case "Withdrawn": return { ...s, balance: s.balance - e.amount };
  }
};

export function decide(cmd: Command, s: State): Event[] {
  switch (cmd.type) {
    case "Withdraw":
      if (!s.exists) throw new AccountNotFound();
      if (cmd.amount > s.balance) throw new InsufficientFunds();
      return [{ type: "Withdrawn", amount: cmd.amount }];
    // ...
  }
}

// handler
const { events, version } = await store.read(`account-${id}`);
const newEvents = decide(cmd, events.reduce(evolve, initial));
await store.append(`account-${id}`, newEvents, { expectedVersion: version });   // conflict -> retry or reject
```

## Stores

| Option | Notes |
|--------|-------|
| EventStoreDB / KurrentDB | Purpose-built: streams, subscriptions, projections |
| Marten (PostgreSQL, .NET) | Event store + document DB + projections |
| Axon Server (Java) | Framework + server |
| PostgreSQL tables | Simple, transactional; you build subscriptions (see projections file) |
| DynamoDB | Stream per partition key, conditional writes for versions |
| Kafka | Not an event store for aggregates (no per-entity optimistic concurrency); use for distributing events |

## Snapshots

Only when streams are long and rehydration is slow (measure). Snapshot every N events; snapshots are a cache (rebuildable,
versioned with the state shape). Prefer short streams by design (close the books: "AccountingPeriodClosed").

## Versioning

| Technique | Use |
|-----------|-----|
| Weak schema (tolerant reader) | Additive changes; defaults for missing fields |
| Upcasting | Transform old event versions to new on read |
| New event type | Meaning changed (`PriceChangedV2`) |
| Copy-and-transform migration | Rare: rewrite a stream into a new store/stream |

## Privacy (GDPR erasure)

- Keep personal data out of events (reference a personal-data store by ID), or
- Crypto-shredding: encrypt personal fields with a per-subject key; delete the key to erase.
- Record retention rules per stream type.

## Testing

```
given [Opened, Deposited(100)] when Withdraw(30) then [Withdrawn(30)]
given [Opened, Deposited(10)]  when Withdraw(30) then throws InsufficientFunds
```

## Sources

Greg Young, "CQRS Documents" and *Versioning in an Event Sourced System*; Martin Fowler, "Event Sourcing" and "CQRS";
Oskar Dudycz, event-driven.io articles; Jérémie Chassaing, "Functional Event Sourcing Decider".
