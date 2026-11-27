---
name: monolith-to-microservices-planner
description: "Plan an incremental migration from a monolith to services that delivers value at each step and can stop safely at any point: deciding whether to migrate at all (goals, costs, the modular monolith alternative), prerequisites (CI/CD, observability, platform, team ownership), choosing the first service (low coupling, high value, change frequency), extraction patterns (strangler fig, branch by abstraction, parallel run, decorating collaborator, change data capture), splitting the database (data ownership, sync strategies, foreign keys across services, reporting), sequencing by dependency and value, team and platform changes, metrics that prove progress (lead time, deploy frequency, change failure rate), and stop criteria. Reviews plans for big-bang rewrites, extracting the most tangled module first, splitting code but keeping the shared database, no platform readiness, and migrations without measurable goals. Use when planning or reviewing a monolith decomposition."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Monolith to Microservices Planner

Most monolith migrations fail in one of two ways. The big-bang rewrite never catches up with the system it replaces.
The code-only split extracts services that still share one database, so they still deploy together, now with network
calls in between. A good migration is a sequence of small extractions, each shipping on its own, each moving data
ownership along with the code, each measured against the goal that justified the migration. And the plan has a
stopping point, because a well-modularised monolith plus three extracted services is often the right end state.

## Trigger Conditions

Activate this skill when the user:
- Plans to break up a monolith or asks where to start
- Is mid-migration with services that still share a database or deploy together
- Needs a business case, sequencing, or success metrics for a decomposition

Boundary design: [microservices-boundary-designer](../microservices-boundary-designer/SKILL.md). Routing traffic during the migration: [strangler-fig-migration-planner](../strangler-fig-migration-planner/SKILL.md).
Staying monolithic but modular: [modular-monolith-designer](../modular-monolith-designer/SKILL.md).

## Workflow

```
1. WHY       -> concrete goals (independent deploys for team X, scale component Y, isolate PCI); baseline metrics
2. ALTERNATIVE -> could modularising the monolith meet the goals? (modular-monolith-designer)
3. READY     -> CI/CD per service, observability, platform, on-call ownership (references/migration-playbook.md)
4. MAP       -> capabilities, coupling evidence, data ownership; target boundaries
5. FIRST     -> low coupling, meaningful value, frequent change (scorecard below)
6. EXTRACT   -> strangler fig / branch by abstraction; move data with the code (references/data-migration.md)
7. MEASURE   -> lead time, deploy frequency, change failure rate, incidents; decide next or stop
```

## Choosing the First Extraction

| Factor | Good first candidate | Bad first candidate |
|--------|----------------------|---------------------|
| Coupling | Few inbound calls, owns its tables | Core domain everything depends on |
| Value | Unblocks a team or a scaling problem | Nobody waits for it |
| Change rate | Changes often (benefit shows fast) | Frozen legacy |
| Risk | Failure is contained (notifications, search) | Payments on day one |
| Data | Clear ownership | Tables joined by half the codebase |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| MM001 | high | Big-bang rewrite or freeze of the monolith until the new system is done |
| MM002 | high | Services extracted but still reading/writing the monolith's tables |
| MM003 | high | No measurable goal or baseline; no stop criteria |
| MM004 | medium | First extraction is the most coupled, highest-risk module |
| MM005 | medium | No CI/CD, tracing or ownership model for new services |
| MM006 | medium | No rollback path for each extraction (parallel run, feature flags) |
| MM007 | low | Team structure unchanged (Conway's law pulls back to the old shape) |

## Output

Goals and baseline, go/no-go on migrating, readiness gaps, target boundaries, ordered extraction roadmap with patterns
and data moves per step, metrics and stop criteria.

## Additional Resources

| File | Content |
|------|---------|
| [migration-playbook.md](references/migration-playbook.md) | Readiness checklist, extraction patterns, roadmap template, metrics, stop criteria, sources |
| [data-migration.md](references/data-migration.md) | Splitting the database: ownership, sync strategies, CDC, foreign keys, joins, reporting, cutover |
