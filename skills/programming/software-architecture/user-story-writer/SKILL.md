---
name: user-story-writer
description: "Write user stories that teams can estimate, build and verify: the Connextra form used well (a real role, a concrete capability, a business outcome), INVEST checks, the three Cs (card, conversation, confirmation), job stories for context-driven needs, splitting large stories with proven patterns (workflow steps, business rules, data variations, interfaces, happy path first, CRUD operations, performance later, spikes) while keeping each slice vertical and valuable, story mapping to plan releases around user journeys, attaching acceptance criteria, and handling technical work and non-functional requirements without fake 'as a developer' stories. Includes templates, splitting cheat sheet and before/after rewrites. Reviews backlogs for stories written as tasks, horizontal slices (backend only, UI only), missing 'so that', epics disguised as stories, solution-dictating stories and stories with no acceptance criteria. Use when writing, splitting or reviewing user stories or a backlog."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# User Story Writer

A user story is a placeholder for a conversation about a user's need, small enough to finish in a few days and
valuable enough to ship on its own. Most backlogs are full of tasks wearing story clothes: "As a developer, I want a
database table", "Build the API for orders", or one story that is really three months of work. This skill writes stories
around real users and outcomes, checks them against INVEST, splits big ones into thin vertical slices that each deliver
value, and maps them so the first release is a usable path through the product.

## Trigger Conditions

Activate this skill when the user:
- Writes or refines user stories, epics or a product backlog
- Needs to split a story that's too big for a sprint
- Builds a story map for a release or MVP

Acceptance criteria: [acceptance-criteria-writer](../acceptance-criteria-writer/SKILL.md). Breaking stories into engineering tasks:
[feature-spec-to-tasks-breakdown-planner](../feature-spec-to-tasks-breakdown-planner/SKILL.md). Uncertain stories: [technical-spike-planner](../technical-spike-planner/SKILL.md).

## Template

```
Title: Reorder a previous order
As a returning customer
I want to reorder everything from a past order in one step
So that restocking my usual items takes seconds instead of searching for each one

Acceptance criteria: (Given/When/Then, see acceptance-criteria-writer)
Notes: out-of-stock items are skipped with a message; prices are current prices, not old ones
```

## INVEST

| Letter | Check | Fix if it fails |
|--------|-------|-----------------|
| Independent | Can ship without another story | Reorder, merge, or split differently |
| Negotiable | States the need, not the full solution | Move design details to notes/conversation |
| Valuable | A user or the business notices when it ships | Combine horizontal pieces into a vertical slice |
| Estimable | The team understands it well enough | Spike or conversation first |
| Small | Fits in a few days | Split (references/splitting-patterns.md) |
| Testable | Has acceptance criteria | Write them |

## Workflow

```
1. USERS     -> real roles/personas and their goals (not "user", not "developer")
2. MAP       -> story map: journey steps across, stories down, release slices (references/story-mapping-and-examples.md)
3. WRITE     -> role, capability, outcome; notes for constraints
4. CHECK     -> INVEST; rewrite tasks as user-visible outcomes
5. SPLIT     -> vertical slices with splitting patterns; happy path first
6. CONFIRM   -> acceptance criteria per story; definition of ready
7. REFINE    -> conversation with the team; estimate; order by value and risk
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| US001 | high | Stories that are tasks or horizontal layers ("build the API", "create table") |
| US002 | high | Epics in a sprint (weeks of work, many acceptance paths) |
| US003 | medium | No outcome ("so that") or a circular one ("so that I can reorder") |
| US004 | medium | Generic role ("as a user") hiding different needs |
| US005 | medium | Solution dictated in the story (UI details, technology) |
| US006 | medium | No acceptance criteria |

## Output

Story map, stories with role/capability/outcome and acceptance criteria, splits for large stories, release slices, and
review findings for an existing backlog.

## Additional Resources

| File | Content |
|------|---------|
| [splitting-patterns.md](references/splitting-patterns.md) | Splitting patterns with examples, vertical slicing, handling technical work and NFRs |
| [story-mapping-and-examples.md](references/story-mapping-and-examples.md) | Story mapping steps, job stories, before/after rewrites, definition of ready, sources |
