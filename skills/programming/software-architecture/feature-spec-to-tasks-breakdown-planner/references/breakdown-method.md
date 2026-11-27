# Breakdown Method

## Reading the spec

Extract into a table: goals (with metrics), in scope, out of scope, acceptance criteria, NFRs, dependencies (teams,
vendors), open questions, assumptions. Every open question gets an owner and a date; tasks depending on it are marked
blocked.

## Walking skeleton

The smallest implementation that exercises the whole architecture end to end in production behind a flag: a real UI
entry, a real endpoint, a real table, deployed through the real pipeline, with logging. It flushes out integration,
deployment and permission problems in week one.

## Slicing

Order slices by: risk reduction first, then value. Each slice: user-visible, testable against acceptance criteria,
releasable behind the flag. Use the splitting patterns from user-story-writer (workflow steps, rules, data variations,
happy path first).

## Dependency graph

```mermaid
flowchart LR
  A[API contract: OpenAPI for reorder] --> B[Backend: reorder endpoint]
  A --> C[Frontend: reorder button with mocked API]
  D[Migration: reorder_events table] --> B
  B --> E[Integration test end to end]
  C --> E
  E --> F[Flag rollout 10%]
```
Contract-first (API schema, event schema, mocks) lets frontend and backend proceed in parallel. The critical path is the
longest chain; shorten it by splitting or parallelising tasks on it.

## Estimating

Estimate slices in ranges (best/likely/worst days) and add them; report a range with confidence ("3-5 weeks, 80%").
Re-estimate after the skeleton ships: the first slice reveals most of the unknowns.

## Sources

Alistair Cockburn, "Walking Skeleton"; Jeff Patton, *User Story Mapping*; Gojko Adzic and David Evans, *Fifty Quick Ideas
to Improve Your User Stories*; Steve McConnell, *Software Estimation*.
