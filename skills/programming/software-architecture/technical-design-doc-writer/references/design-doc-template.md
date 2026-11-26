# Design Doc Template

```markdown
# <Title>
Author(s) · Reviewers (by concern) · Status: Draft | In review | Approved | Implemented | Abandoned · Last updated

## Context and problem
What's broken or missing, for whom, with evidence (metrics, incidents, customer asks). Why now.

## Goals
- Measurable outcomes: "p99 checkout latency < 400 ms at 3x current peak"

## Non-goals
- Things reasonable people might expect that this doc does not do: "No change to the mobile app in this phase"

## Requirements
Functional bullets; non-functional with numbers (load, latency, availability, retention, compliance).

## Proposed design
### Overview          (one diagram + one paragraph)
### Detailed design   (components, APIs, data model, key flows as sequence diagrams)
### Capacity          (estimates and headroom)
### Failure modes     (what fails, detection, behaviour, recovery)

## Alternatives considered
| Option | Pros | Cons | Why not |

## Cross-cutting concerns
Security · Privacy/data protection · Reliability/SLOs · Observability · Cost · Operability/on-call · Accessibility (UI) ·
Compatibility/migration · Testing strategy

## Rollout plan
Phases, feature flags, migration steps, success metrics, rollback plan and triggers.

## Risks and open questions
| Risk/question | Impact | Mitigation/owner |

## Milestones
```

## Strong vs weak

| Section | Weak | Strong |
|---------|------|--------|
| Goals | "Improve performance" | "Reduce p99 search latency from 1.2 s to < 300 ms at 2k req/s" |
| Alternatives | "We could also use X, but it's worse" | Table with real pros/cons and the deciding factor |
| Failure modes | "Errors are handled gracefully" | "If the pricing service times out (500 ms), we serve cached prices < 5 min old and flag the order for repricing" |
| Rollout | "Deploy and monitor" | "Shadow traffic 1 week -> 5% flag -> 50% -> 100%; rollback by flag; gate on error rate < 0.1%" |

## Length

Small change: 2-4 pages. New service: 5-10 pages. Put detail in appendices; the first page must let a busy reader decide
whether to engage.
