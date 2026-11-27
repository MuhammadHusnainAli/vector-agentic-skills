---
name: technology-stack-selector
description: "Select languages, frameworks, databases, messaging, infrastructure and SaaS for a product or team with a defensible process instead of hype: deriving criteria from requirements, team skills and hiring market, constraints and existing estate, the 'boring technology' budget (innovation tokens), maturity and community health signals, total cost and licensing (including source-available licence changes), operability and security posture, lock-in and exit cost, time-boxed spikes for the uncertain criteria, and adoption via a technology radar. Includes stack templates for common product types (B2B SaaS, consumer mobile backend, data-heavy platform, regulated fintech), a due-diligence checklist for open source and vendors, and a decision record format. Reviews selections for résumé-driven choices, too many new technologies at once, ignoring the team's skills, licences not checked, no exit plan and stacks that differ per team without reason. Use when choosing a technology stack or evaluating a specific technology."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Technology Stack Selector

The best stack is usually the one your team already knows well enough to operate at 3 a.m., plus one or two new pieces
that solve a problem the old ones can't. Technology decisions go wrong when novelty is the criterion, when five new
things are adopted at once, or when the licence changed last year and nobody noticed. This skill derives criteria from
requirements and the team, spends innovation deliberately, checks maturity, licensing and exit costs, runs spikes where
the answer is uncertain, and records the choice.

## Trigger Conditions

Activate this skill when the user:
- Chooses a stack for a new product, service or platform
- Evaluates a specific technology (framework, database, queue, cloud service, SaaS)
- Wants to standardise technologies across teams or build a tech radar

Scoring options: [architecture-tradeoff-analyzer](../architecture-tradeoff-analyzer/SKILL.md) (`weighted_matrix.py`). Buy vs build: [build-vs-buy-evaluator](../build-vs-buy-evaluator/SKILL.md).
Serverless fit: [serverless-architecture-evaluator](../serverless-architecture-evaluator/SKILL.md).

## Innovation Tokens

Each team gets about three tokens (Dan McKinley). Every new language, database or paradigm costs one. Spend them where
the product differentiates; use proven, boring options everywhere else.

## Workflow

```
1. NEEDS     -> requirements, NFRs, constraints, team skills, hiring market, existing estate (references/selection-process.md)
2. LONGLIST  -> 3-5 candidates per layer; include "what we already run"
3. FILTER    -> knock-outs: licence, compliance, required features, support, region availability
4. DILIGENCE -> maturity, community, security record, vendor health, total cost, exit cost (references/due-diligence.md)
5. SPIKE     -> time-boxed proof for uncertain criteria (performance, integration, developer experience)
6. SCORE     -> weighted matrix with evidence; count innovation tokens
7. DECIDE    -> ADR; add to the tech radar (adopt/trial/assess/hold); adoption and exit plan
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| TS001 | high | Licence/compliance not checked (AGPL, SSPL, BSL, source-available changes, export rules) |
| TS002 | high | More new technologies than the team can learn and operate (> 2-3 innovation tokens) |
| TS003 | medium | Choice driven by popularity or résumés, not by requirements |
| TS004 | medium | No spike for decisive uncertain criteria |
| TS005 | medium | No exit plan or lock-in assessment for a critical vendor |
| TS006 | low | Different stacks per team without a reason (fragmented expertise and tooling) |

## Output

Criteria from requirements, candidate longlist and shortlist, due-diligence results, spike plans and results, scored
comparison, recommendation with innovation-token count, ADR and radar entry.

## Additional Resources

| File | Content |
|------|---------|
| [selection-process.md](references/selection-process.md) | Criteria catalogue, stack templates per product type, spikes, tech radar, standardisation, sources |
| [due-diligence.md](references/due-diligence.md) | Open source and vendor checklists, licence guide, health signals, cost and exit assessment |
