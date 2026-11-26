# Boundary Heuristics

## Start from capabilities, not entities

A business capability is something the business does (price products, fulfil orders, collect payments, manage
catalogue), stable over years, with its own language and rules. Entities (Customer, Product) appear in many capabilities
with different meanings: a "Product" in Catalogue (descriptions, images), Pricing (price lists, discounts) and
Fulfilment (weight, dimensions) are three models, owned by three contexts.

| Entity split (avoid) | Capability split (prefer) |
|----------------------|---------------------------|
| ProductService serves everyone | Catalogue, Pricing and Inventory each own their view of a product |
| Every feature changes 3 services | A pricing rule change touches Pricing only |
| Chatty sync calls for every request | Each service has the data it needs (own + replicated) |

## Data ownership

- Exactly one service writes each piece of data; it publishes changes (events) and/or serves queries.
- Other services keep local, read-only copies of what they need (denormalised projections), accepting eventual
  consistency.
- Reference data (countries, currencies) can be shared libraries or replicated configuration.

## Evidence from the existing system

| Signal | How to measure | Meaning |
|--------|----------------|---------|
| Change coupling | `git log --name-only` over 6-12 months; count file pairs changed in the same commit/PR | High co-change across a proposed boundary = wrong boundary |
| Runtime coupling | Tracing (call graphs per request), call counts between candidates | Chatty pairs belong together or need async contracts |
| Data coupling | Which modules read/write which tables (query logs, ORM mapping) | Shared writers must be resolved before splitting |
| Team coupling | Who changes what (CODEOWNERS, commit authors) | Boundaries should match team ownership |

Change-coupling one-liner:
```bash
git log --since=12.months --name-only --pretty=format:'--' | awk '/^--$/{if(n)for(i in f)for(j in f)if(i<j)c[i" "j]++;delete f;n=0;next}NF{f[$0]=1;n++}END{for(k in c)print c[k],k}' | sort -rn | head -50
```

## Cross-boundary queries

| Need | Options |
|------|---------|
| Show data from several services on one screen | API composition in a BFF/gateway; or a read model fed by events |
| Search across services | Dedicated search service built from events |
| Reports | Analytics pipeline (CDC/events into a warehouse), never cross-service joins |

## Cross-boundary transactions

If two pieces of data must change atomically almost every time, they probably belong to the same service. Otherwise use
sagas with compensation (`saga-pattern-designer`) and design for eventual consistency in the UX.

## Team alignment

Conway's law: systems mirror communication structures. Team Topologies: stream-aligned teams own services end to end;
a service should fit one team's cognitive load. Change the team design and the architecture together (inverse Conway
manoeuvre).
