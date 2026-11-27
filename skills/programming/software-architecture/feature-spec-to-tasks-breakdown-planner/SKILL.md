---
name: feature-spec-to-tasks-breakdown-planner
description: "Turn a feature spec, PRD or design doc into an ordered plan of small engineering tasks that a team (or coding agents) can pick up in parallel: reading the spec for scope, acceptance criteria and open questions, finding the walking skeleton (thinnest end-to-end path), vertical slicing into shippable increments, deriving tasks per slice across layers (schema and migrations, API contract, domain logic, UI, integrations, observability, docs), dependency graph and critical path, parallel tracks and contract-first work to unblock teams, feature flags for incremental delivery, task sizing (half a day to two days), definition of done per task, risk-first ordering with spikes, and range estimates. Includes a breakdown template, task card format and worked example. Reviews plans for layer-by-layer phases, oversized tasks, hidden dependencies and missing rollout or monitoring tasks. Use when planning implementation of a feature."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Feature Spec to Tasks Breakdown Planner

A spec says what to build; a plan says in what order, in what pieces, by whom, and how you'll know each piece is done.
The common failure is layer-by-layer planning: database this week, API next week, UI after that, integration at the end,
when every surprise lands at once. This skill breaks a spec into thin vertical slices starting with a walking skeleton,
derives small tasks for each slice including the forgotten ones (migrations, flags, metrics, docs), lays out
dependencies so work runs in parallel, and puts the riskiest unknowns first.

## Trigger Conditions

Activate this skill when the user:
- Has a PRD, feature spec, design doc or epic and needs an implementation plan
- Wants tasks for a team, a sprint, or coding agents working in parallel
- Has a plan that delivers nothing until the end, or keeps slipping on hidden dependencies

Upstream artefacts: [technical-design-doc-writer](../technical-design-doc-writer/SKILL.md), [user-story-writer](../user-story-writer/SKILL.md), [acceptance-criteria-writer](../acceptance-criteria-writer/SKILL.md). Unknowns:
[technical-spike-planner](../technical-spike-planner/SKILL.md).

## Workflow

```
1. READ      -> goals, scope, non-goals, acceptance criteria; list open questions and assumptions (references/breakdown-method.md)
2. RISKS     -> unknowns and risky integrations; spikes first
3. SKELETON  -> thinnest end-to-end path behind a feature flag (UI -> API -> data, real deploy)
4. SLICES    -> vertical increments in value order, each demoable and releasable
5. TASKS     -> per slice: contract, schema/migration, domain, API, UI, integration, tests, observability, docs
6. GRAPH     -> dependencies, critical path, parallel tracks (contract-first to decouple)
7. SIZE      -> 0.5-2 days per task, definition of done, range estimate per slice (references/task-templates.md)
```

## Commonly Forgotten Tasks

Migrations and backfills, feature flag setup and cleanup, permissions/roles, audit logging, metrics and alerts,
dashboards, error states and empty states, analytics events, documentation and changelog, load testing for hot paths,
data retention/privacy, rollout and rollback plan, support/runbook updates, removing old code paths.

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| TB001 | high | Layer-by-layer phases; nothing usable until the final phase |
| TB002 | high | Open spec questions planned around as if answered |
| TB003 | medium | Tasks larger than ~2 days or without a clear done state |
| TB004 | medium | Hidden dependencies; critical path not identified |
| TB005 | medium | Missing migration, rollout, monitoring or cleanup tasks |
| TB006 | low | Risky unknowns scheduled late instead of spiked early |

## Output

Open questions, risk list and spikes, walking skeleton, ordered slices, task cards with dependencies and done criteria,
critical path and parallel tracks, and range estimates.

## Additional Resources

| File | Content |
|------|---------|
| [breakdown-method.md](references/breakdown-method.md) | Reading a spec, walking skeleton, slicing, dependency graphs, parallel work, estimating in ranges, sources |
| [task-templates.md](references/task-templates.md) | Task card format, definition of done, worked example from spec to tasks, plans for coding agents |
