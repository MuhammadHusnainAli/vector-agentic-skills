---
name: architecture-decision-record-writer
description: "Write architecture decision records that future engineers can trust, and keep the ADR log healthy: when a decision deserves an ADR, templates (Nygard, MADR 4, Y-statements, Tyree-Akerman for heavyweight decisions), writing the context with forces and constraints, options with honest pros and cons, the decision with its rationale, consequences including negative ones, status lifecycle (proposed, accepted, rejected, deprecated, superseded), superseding instead of editing, review and approval flow in pull requests, linking ADRs to code and diagrams, and tooling. Ships adr_index.py, which checks an ADR folder for duplicate or missing numbers, broken links, one-way or missing supersession links, missing Context/Decision/Consequences sections, non-standard statuses and stale proposals, and generates or verifies the index table in a README for CI. Reviews ADRs for missing alternatives and edited accepted records. Use when writing ADRs or setting up an ADR practice."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Architecture Decision Record Writer

An ADR captures one significant decision: the context that forced it, the options considered, what was chosen and what
it will cost. Two years later it's the only answer to "why on earth did we do it this way?", and it's how new people
avoid re-litigating settled questions. ADRs fail when they're written after the fact as justification, list one option,
hide the downsides, or get edited when the decision changes instead of superseded. This skill writes ADRs that hold up
and keeps the log consistent with `scripts/adr_index.py`.

## Trigger Conditions

Activate this skill when the user:
- Makes or documents a significant technical decision
- Starts an ADR practice or cleans up an existing ADR folder
- Needs an ADR template, review checklist or CI check for ADRs

Options analysis: [architecture-tradeoff-analyzer](../architecture-tradeoff-analyzer/SKILL.md) (`weighted_matrix.py`). Larger proposals: [rfc-proposal-writer](../rfc-proposal-writer/SKILL.md),
[technical-design-doc-writer](../technical-design-doc-writer/SKILL.md). Diagrams: [c4-model-diagram-generator](../c4-model-diagram-generator/SKILL.md).

## Does It Need an ADR?

Write one when the decision is hard to reverse, affects several teams or components, has real alternatives, or will
puzzle future readers: architecture styles, data stores, frameworks, integration patterns, security models, build vs buy,
cross-cutting conventions. Skip it for local, easily changed choices.

## Workflow

```
1. TRIGGER   -> decision qualifies (above); assign the next number; status Proposed
2. CONTEXT   -> forces, constraints, requirements (quality attributes), facts with numbers (references/adr-templates.md)
3. OPTIONS   -> at least 2 real options + "do nothing" where relevant; pros/cons per option
4. DECIDE    -> chosen option and why it wins against the forces; who decided
5. CONSEQUENCES -> positive, negative, risks, follow-up work, revisit triggers
6. REVIEW    -> PR with stakeholders; status Accepted/Rejected on merge (references/adr-practice.md)
7. MAINTAIN  -> never rewrite accepted ADRs: supersede; python scripts/adr_index.py docs/adr --check docs/adr/README.md in CI
```

## Script Findings (adr_index.py)

| Code | Severity | Meaning |
|------|----------|---------|
| AD001 | error | Duplicate ADR number |
| AD002 | warning | Gaps in numbering |
| AD003 | error | Broken relative link |
| AD004 | error | Superseded without a link to the successor |
| AD005 | warning | Supersession recorded only one way |
| AD006 | warning | Missing Context, Decision or Consequences section |
| AD007 | warning | Missing or non-standard status |
| AD008 | info | Proposed for longer than `--stale-days` |
| AD009 | error | README index block out of date (`--check`) |

## Scripts

```bash
python scripts/adr_index.py docs/adr                                   # check
python scripts/adr_index.py docs/adr --index                           # print index table
python scripts/adr_index.py docs/adr --update docs/adr/README.md        # rewrite <!-- adr-index:start/end --> block
python scripts/adr_index.py docs/adr --check docs/adr/README.md --json # CI
```
Exit codes: 0 clean, 1 errors or warnings, 2 bad arguments.

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| ADR001 | high | Only one option considered; no alternatives or rejected options recorded |
| ADR002 | high | Accepted ADR edited to reflect a new decision instead of superseded |
| ADR003 | medium | No negative consequences or risks listed |
| ADR004 | medium | Context without the forces/constraints that drove the decision |
| ADR005 | low | ADRs stored outside the repository or not linked from the code they govern |

## Output

ADR in the chosen template, review checklist, folder conventions, CI check, and findings for existing ADRs.

## Additional Resources

| File | Content |
|------|---------|
| [adr-templates.md](references/adr-templates.md) | Nygard, MADR 4, Y-statement and lightweight templates with a worked example; writing guidance |
| [adr-practice.md](references/adr-practice.md) | Lifecycle, review flow, numbering and folders, superseding, tooling, decision logs at scale, sources |
