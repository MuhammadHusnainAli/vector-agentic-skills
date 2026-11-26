---
name: read-replica-routing-designer
description: "Design read scaling with database replicas without serving users stale or inconsistent data: which reads can tolerate replication lag, routing at the driver, ORM, proxy or service layer, read-your-writes consistency (sticky primary after writes, LSN/GTID-based waits, session tokens), monotonic reads, transactions and replicas, lag monitoring and automatic fallback to the primary, replica pools and load balancing, failover effects on routing, cross-region replicas, and when caches, materialised views or sharding fit better. Includes routing examples for Django, Rails, SQLAlchemy, Spring, Prisma, EF Core and ProxySQL/pgpool. Reviews designs for reads right after writes going to replicas, routing inside transactions, no lag limits, replicas sized smaller than the primary, and analytics queries on serving replicas. Use when adding read replicas, splitting reads and writes, or debugging stale reads."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Read Replica Routing Designer

Read replicas multiply read capacity cheaply, and they introduce a new bug: the user saves a change, the page reloads
from a replica a few hundred milliseconds behind, and their change has "disappeared". Replication lag is usually small
and occasionally huge (a long migration, a vacuum, a network blip). Routing has to know which reads tolerate staleness,
keep users' own writes visible, and fall back to the primary when replicas fall behind. This skill designs that routing.

## Trigger Conditions

Activate this skill when the user:
- Adds read replicas or a reader endpoint (RDS, Aurora, Cloud SQL, Azure, self-managed)
- Splits reads and writes in an ORM, driver or proxy
- Has stale reads after writes or inconsistent pages
- Needs more read capacity and is weighing replicas vs caching

Caching alternative: [redis-cache-strategy-designer](../redis-cache-strategy-designer/SKILL.md). Pools per replica: [database-connection-pool-tuner](../database-connection-pool-tuner/SKILL.md). Repositories:
[orm-repository-layer-writer](../orm-repository-layer-writer/SKILL.md).

## Read Classification

| Read | Route | Why |
|------|-------|-----|
| Inside a transaction that writes | Primary | Consistency within the transaction |
| User's own data right after they changed it | Primary (sticky window) or wait for replica LSN | Read-your-writes |
| Money, inventory, auth decisions, uniqueness checks | Primary | Correctness |
| Lists, search, dashboards, other users' public data | Replica | Tolerates seconds of lag |
| Reports, exports, analytics | Dedicated analytics replica | Don't slow serving replicas |

## Workflow

```
1. CLASSIFY  -> label each query/use case: primary-required, replica-ok, analytics (table above)
2. ROUTE     -> mechanism: ORM router, driver, proxy, or explicit repository methods (references/routing-implementations.md)
3. CONSISTENT-> read-your-writes: sticky primary for N seconds after a write, or LSN/GTID tokens (references/consistency-techniques.md)
4. LAG       -> max acceptable lag per class; exclude lagging replicas; fall back to primary with a budget
5. CAPACITY  -> replicas sized like the primary; pools per replica; load balancing
6. FAILOVER  -> what happens to routing when the primary changes or a replica dies
7. MONITOR   -> lag per replica, routed query share, fallback rate, stale-read reports
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| RR001 | high | Reads after a write in the same user flow go to a replica (users see stale data) |
| RR002 | high | Correctness-critical reads (balances, permissions, uniqueness) served from replicas |
| RR003 | high | Queries inside write transactions routed to replicas |
| RR004 | medium | No lag threshold or fallback when replicas fall behind |
| RR005 | medium | Analytics/report queries on serving replicas |
| RR006 | medium | Replicas smaller than the primary (they fall behind under write load or after failover) |
| RR007 | low | No metrics for replica lag and routing decisions |

## Output

Query classification, routing design and code for the stack, consistency mechanism, lag thresholds and fallback,
capacity and failover plan, monitoring, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [consistency-techniques.md](references/consistency-techniques.md) | Lag causes, sticky primary windows, LSN/GTID waits, session tokens, monotonic reads, cross-region |
| [routing-implementations.md](references/routing-implementations.md) | Django, Rails, SQLAlchemy, Spring, Prisma, EF Core, ProxySQL/pgpool examples, failover, alternatives |
