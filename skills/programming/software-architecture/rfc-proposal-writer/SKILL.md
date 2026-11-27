---
name: rfc-proposal-writer
description: "Write engineering RFCs (requests for comments) that build consensus across teams for changes no single team can decide alone: org-wide standards, platform changes, deprecations, new languages or frameworks, process changes and cross-cutting architecture. Covers when an RFC is the right tool, structure (summary, motivation with evidence, guide-level and reference-level explanation, drawbacks, alternatives, prior art, adoption and migration plan, unresolved questions), pre-socialising with key stakeholders, the comment period, shepherds and final comment period, handling objections, recording the outcome, and setting up an RFC process with statuses and a repository. Includes templates modelled on Rust, Python PEP and company RFC processes, plus a facilitation guide. Reviews RFCs for weak motivation, no migration path, hidden costs to other teams, missing drawbacks, scope too broad for one RFC and decisions taken outside the process. Use when proposing cross-team changes or running an RFC process."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# RFC Proposal Writer

An RFC is how an engineering organisation decides things that affect many teams: adopting a new language, deprecating a
platform, changing how every service handles authentication. Unlike a design doc, its main job is consensus. The people
affected need to understand the change, see that their concerns were heard, and know what it will cost them. RFCs fail
when the motivation is "this is better", the migration burden lands on other teams without a plan, or the decision was
already made in a hallway. This skill writes proposals that persuade with evidence and runs a process that ends in a
recorded decision.

## Trigger Conditions

Activate this skill when the user:
- Proposes a change affecting several teams (standards, platforms, deprecations, tooling, process)
- Writes an RFC, PEP-style proposal or engineering proposal
- Sets up or improves an RFC process

Single-team designs: [technical-design-doc-writer](../technical-design-doc-writer/SKILL.md). Recording the outcome: [architecture-decision-record-writer](../architecture-decision-record-writer/SKILL.md).
Technology choices: [technology-stack-selector](../technology-stack-selector/SKILL.md).

## RFC vs Design Doc vs ADR

| Artefact | Purpose | Audience | Decided by |
|----------|---------|----------|------------|
| RFC | Consensus on a cross-team change | Whole org or several teams | Process (shepherd, approvers, comment period) |
| Design doc | How one team builds something | Team + reviewers | Team with reviewers |
| ADR | Record of one decision | Future engineers | Whoever owns the decision |

## Workflow

```
1. CHECK     -> needs cross-team consensus? Otherwise design doc or ADR
2. PRE-WIRE  -> talk to the most affected teams first; collect concerns (references/rfc-process.md)
3. WRITE     -> summary, motivation with evidence, proposal, drawbacks, alternatives, migration (references/rfc-template.md)
4. PUBLISH   -> status Open; comment period (e.g. 2 weeks); shepherd assigned
5. ITERATE   -> answer every substantive comment in the doc; update the proposal
6. FCP       -> final comment period (e.g. 1 week) with a proposed disposition: accept, reject, postpone
7. RECORD    -> outcome, approvers, ADR; track adoption
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| RF001 | high | No migration plan or cost estimate for affected teams |
| RF002 | high | Motivation without evidence (incidents, metrics, costs, developer survey) |
| RF003 | medium | Drawbacks section empty or token |
| RF004 | medium | Alternatives (including "do nothing") not evaluated |
| RF005 | medium | Scope too broad: several independent decisions in one RFC |
| RF006 | low | Comments resolved in chat but not reflected in the document |

## Output

RFC document, stakeholder list and pre-wiring notes, comment-period plan, FCP summary, and an outcome record; or a
process definition for the organisation.

## Additional Resources

| File | Content |
|------|---------|
| [rfc-template.md](references/rfc-template.md) | Template with prompts, strong motivation and drawbacks examples, migration plan table |
| [rfc-process.md](references/rfc-process.md) | Statuses, roles, timelines, pre-wiring, handling objections, outcome records, metrics, sources |
