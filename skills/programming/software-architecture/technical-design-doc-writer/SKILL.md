---
name: technical-design-doc-writer
description: "Write technical design documents that get to a sound decision quickly and remain useful after launch: when a design doc is worth writing, structure (context, goals and non-goals, requirements with numbers, proposed design, alternatives considered, cross-cutting concerns such as security, privacy, reliability, observability, cost and migration, rollout and rollback, risks and open questions, milestones), writing the proposed design at the right depth with diagrams, API and data sketches, capacity estimates, failure modes, and a testing strategy, plus running the review: reviewers by concern, async comments, decision meeting, sign-off and keeping the doc current. Includes a template, section prompts, a reviewer checklist and examples of strong vs weak sections. Reviews docs for missing non-goals, no alternatives, unquantified requirements, hand-waved failure handling, no rollout plan and solution-first writing. Use when writing or reviewing a design doc for a feature, service or system change."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Technical Design Doc Writer

A design doc is cheaper than a wrong implementation. Writing it forces the author to find the gaps, and reviewing it lets
the security engineer, the SRE and the team next door catch problems while they cost a comment instead of a rewrite.
Weak design docs describe the solution the author already chose, skip the alternatives, say "we'll handle errors
gracefully", and never mention rollout. This skill writes docs that state goals and non-goals with numbers, compare real
alternatives, cover failure, security, cost and migration, and run a review that ends in a decision.

## Trigger Conditions

Activate this skill when the user:
- Writes a design doc for a new service, feature, migration or significant change
- Reviews a design doc and wants structured feedback
- Sets up a design review process for a team

Cross-team proposals needing broad consensus: [rfc-proposal-writer](../rfc-proposal-writer/SKILL.md). Single decisions: [architecture-decision-record-writer](../architecture-decision-record-writer/SKILL.md).
Estimates: [capacity-estimation-calculator](../capacity-estimation-calculator/SKILL.md). Diagrams: [c4-model-diagram-generator](../c4-model-diagram-generator/SKILL.md), [sequence-diagram-generator](../sequence-diagram-generator/SKILL.md).

## When to Write One

More than ~2 engineer-weeks of work, new services or data stores, changes to public APIs or data models, security or
privacy impact, cross-team dependencies, or anything hard to reverse. Skip it for small, reversible, local changes.

## Workflow

```
1. FRAME     -> problem, context, goals, non-goals, requirements with numbers (references/design-doc-template.md)
2. ALTERNATIVES -> 2-3 real options sketched before deepening one
3. DESIGN    -> chosen option: architecture diagram, APIs, data model, flows, capacity, failure modes
4. CONCERNS  -> security, privacy, reliability, observability, cost, operability, migration, testing
5. ROLLOUT   -> phases, flags, metrics, rollback plan
6. REVIEW    -> reviewers per concern, async comments, decision meeting, sign-off (references/review-process.md)
7. AFTER     -> mark Implemented; record deviations; link ADRs
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| TD001 | high | No alternatives, or straw-man alternatives |
| TD002 | high | Failure modes, rollback or data migration hand-waved |
| TD003 | medium | Requirements not quantified (latency, throughput, availability, data size) |
| TD004 | medium | Missing non-goals (scope creep in review) |
| TD005 | medium | Security, privacy or cost sections absent for a change that affects them |
| TD006 | low | Solution-first narrative: the problem isn't clear before the design starts |

## Output

Design doc in the template with diagrams and estimates, reviewer list and checklist, open questions, and review findings
for an existing doc.

## Additional Resources

| File | Content |
|------|---------|
| [design-doc-template.md](references/design-doc-template.md) | Template with section prompts, strong vs weak examples, length guidance |
| [review-process.md](references/review-process.md) | Reviewer selection, checklist per concern, comment etiquette, decision meeting, lifecycle, sources |
