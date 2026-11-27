---
name: architecture-tradeoff-analyzer
description: "Analyse architecture trade-offs rigorously enough to defend the decision: framing the decision and its quality-attribute drivers, generating real options, ATAM-style analysis (utility tree, sensitivity points, trade-off points, risks and non-risks), weighted decision matrices done right (criteria from requirements, weights agreed before scoring, evidence per score, knock-out criteria), sensitivity analysis to see how fragile the ranking is, reversibility and cost of delay (one-way vs two-way doors), and recording the outcome as an ADR. Ships weighted_matrix.py, which scores options from a CSV with weights and must-have knock-outs, ranks them, and reports for each criterion the weight change and score change that would flip the winner, flagging close calls, fragile rankings and criteria that don't discriminate. Reviews analyses for weights chosen after scores, criteria that double-count, scores without evidence and false precision. Use when choosing between architectural options or reviewing a decision."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Architecture Trade-off Analyzer

Every architecture decision trades one quality for another: consistency for availability, flexibility for simplicity,
speed now for cost later. A decision matrix makes the trade-off explicit, but most matrices are rationalisations. The
weights get tuned until the favourite wins, criteria overlap so one concern counts three times, and a 4-vs-5 score
nobody can justify decides a million-dollar choice. This skill structures the analysis around quality-attribute drivers,
keeps weights and scores honest, and uses `scripts/weighted_matrix.py` to show how much the ranking depends on any single
judgement.

## Trigger Conditions

Activate this skill when the user:
- Chooses between architectural options (data stores, styles, platforms, integration approaches)
- Builds or reviews a decision matrix or ATAM-style evaluation
- Needs to defend or challenge a decision

Requirements that drive criteria: [non-functional-requirements-definer](../non-functional-requirements-definer/SKILL.md). Technology choices: [technology-stack-selector](../technology-stack-selector/SKILL.md).
Cost comparison: [build-vs-buy-evaluator](../build-vs-buy-evaluator/SKILL.md) (`tco_compare.py`). Recording: [architecture-decision-record-writer](../architecture-decision-record-writer/SKILL.md).

## Workflow

```
1. FRAME     -> decision, scope, drivers (top quality attributes with scenarios), constraints (references/tradeoff-methods.md)
2. OPTIONS   -> 3-4 real options incl. "evolve what we have"; reversibility of each
3. CRITERIA  -> from drivers; independent (no double counting); knock-outs as must>=N
4. WEIGHTS   -> agreed with stakeholders BEFORE scoring; sum doesn't matter, ratios do
5. SCORE     -> 0-5 with evidence per cell (benchmark, spike, reference, docs) (references/matrix-practice.md)
6. ANALYSE   -> python scripts/weighted_matrix.py options.csv; examine flips, close calls, non-discriminating criteria
7. DECIDE    -> matrix informs, people decide; record risks, trade-offs and revisit triggers in an ADR
```

## Script Findings (weighted_matrix.py)

| Code | Severity | Meaning |
|------|----------|---------|
| WM001 | warning | Top two within 5% of the maximum score |
| WM002 | warning | Winner flips with a <= 25% weight change on one criterion |
| WM003 | info | Criterion doesn't discriminate between options |
| WM004 | info | Option eliminated by a knock-out criterion |

## Scripts

```bash
python scripts/weighted_matrix.py options.csv                 # criterion,weight,Option A,Option B,...
python scripts/weighted_matrix.py options.csv --scale 10 --json
```
Weights are numbers or `must>=N` (knock-out). Exit codes: 0 no warnings, 1 warnings, 2 bad input.

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| TA001 | high | Weights set or changed after scoring |
| TA002 | medium | Overlapping criteria counting one concern several times |
| TA003 | medium | Scores without evidence; no spikes for decisive uncertain scores |
| TA004 | medium | Irreversible decision analysed as casually as a reversible one |
| TA005 | low | Totals reported with false precision; close calls presented as clear wins |

## Output

Decision framing, options with reversibility, criteria and weights with rationale, scored matrix with evidence, sensitivity
results, trade-offs and risks, and an ADR draft.

## Additional Resources

| File | Content |
|------|---------|
| [tradeoff-methods.md](references/tradeoff-methods.md) | ATAM essentials, utility trees, sensitivity/trade-off points, reversibility, cost of delay, common trade-offs |
| [matrix-practice.md](references/matrix-practice.md) | Building honest matrices, scoring rubrics, evidence, bias traps, worked example, sources |
