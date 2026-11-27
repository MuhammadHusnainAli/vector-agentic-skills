---
name: strangler-fig-migration-planner
description: "Plan a strangler fig migration that replaces a legacy system piece by piece while it keeps running: choosing the interception point (reverse proxy, API gateway, event interception, UI composition, database CDC), slicing by business capability, ordering slices by value and risk, routing rules and feature flags per slice, keeping data consistent between old and new (CDC, outbox, anti-corruption layer, reconciliation), parallel runs and dark launches to prove equivalence, rollback per slice, measuring progress (traffic share, retired legacy code), and finally decommissioning. Works for monolith to services, legacy platform to cloud, mainframe offloading and frontend rewrites. Includes a slice plan template, routing examples and a decommissioning checklist. Reviews plans for big-bang cut-overs disguised as phases, new code reading legacy tables directly, no rollback per slice, slices with no user-visible value, and legacy that never actually gets switched off. Use when replacing a legacy system incrementally."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Strangler Fig Migration Planner

Martin Fowler named the pattern after a fig that grows around a host tree until the tree can die. A new system grows
around the legacy one, an interception layer routes one capability at a time to the new code, and the legacy shrinks
until it can be switched off. It beats the big-bang rewrite because value ships continuously and every step can be
rolled back. It fails when the "phases" are really one cut-over, when the new system quietly reads the legacy database,
or when the last 20% of legacy never gets retired and the company runs both forever.

## Trigger Conditions

Activate this skill when the user:
- Replaces a legacy system, monolith, mainframe application or old frontend incrementally
- Needs routing, data sync and rollback per migrated slice
- Has a migration that has stalled with both systems running

Decomposition strategy: [monolith-to-microservices-planner](../monolith-to-microservices-planner/SKILL.md). Integration with legacy models:
[ddd-bounded-context-mapper](../ddd-bounded-context-mapper/SKILL.md) (anticorruption layer). Edge routing: [api-gateway-pattern-designer](../api-gateway-pattern-designer/SKILL.md).

## Interception Points

| Point | Use when |
|-------|----------|
| Reverse proxy / API gateway | Legacy exposes HTTP endpoints or pages |
| UI composition (micro-frontends, route-level) | Rewriting a frontend screen by screen |
| Event interception | Legacy communicates via messages/queues |
| Database CDC | Legacy has no seams; new system reads changes and takes over writes later |
| Branch by abstraction (inside the code) | Callers are internal, not network-visible |

## Workflow

```
1. MAP       -> capabilities, entry points, data ownership, dependencies of the legacy system (references/migration-plan-template.md)
2. INTERCEPT -> choose the interception point(s); put the proxy in front first (no behaviour change)
3. SLICE     -> thin vertical slices by capability; order by value, risk and coupling
4. DATA      -> per slice: who writes, sync direction, ACL translation, reconciliation (references/data-and-cutover.md)
5. PROVE     -> dark launch / parallel run comparing outputs; then route a share of traffic by flag
6. SHIFT     -> 1% -> 10% -> 100% per slice; rollback by routing
7. RETIRE    -> delete legacy code paths and data for the slice; track legacy shrinkage to zero
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SF001 | high | New system reads/writes legacy tables directly instead of through sync or an ACL |
| SF002 | high | No rollback route per slice |
| SF003 | medium | "Phases" that only go live together (big bang in disguise) |
| SF004 | medium | Slices that deliver no value until everything is migrated |
| SF005 | medium | No equivalence check (parallel run/dark launch) for high-risk logic |
| SF006 | medium | No decommissioning plan or metric; legacy kept "just in case" |

## Output

Legacy capability map, interception design, ordered slice plan with data strategy and rollback per slice, verification
approach, progress metrics and decommissioning checklist.

## Additional Resources

| File | Content |
|------|---------|
| [migration-plan-template.md](references/migration-plan-template.md) | Capability mapping, slice ordering, slice plan template, routing examples, progress metrics, sources |
| [data-and-cutover.md](references/data-and-cutover.md) | Data ownership transfer, CDC and outbox sync, reconciliation, parallel runs, cutover and decommissioning checklist |
