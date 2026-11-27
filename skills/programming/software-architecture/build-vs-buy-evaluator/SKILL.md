---
name: build-vs-buy-evaluator
description: "Decide whether to build, buy (SaaS or licensed), adopt open source or partner for a capability, with a decision that accounts for more than the licence price: classifying the capability (core differentiator vs supporting vs commodity, Wardley evolution), requirement fit and gap analysis, total cost of ownership over 3-5 years (build effort, maintenance at 15-25% a year, hosting, on-call, vendor subscriptions, usage growth, price escalators, integration, migration and exit), cost of delay, risk (vendor viability, lock-in, security and compliance, key-person risk), and hybrid options (buy and extend, open source plus support). Ships tco_compare.py, which compares options year by year with discounting, cost of delay and exit costs, finds the crossover year, and shows how much each cost component would have to grow to change the answer. Reviews evaluations for build estimates without maintenance, ignored usage growth, no exit cost and building commodities. Use when deciding to build or buy software or services."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Build vs Buy Evaluator

"We could build that in a sprint" is how companies end up maintaining their own feature-flag service, email pipeline and
billing system for a decade. "Just buy it" is how they end up paying per seat for a tool that covers 60% of the need,
with a price rise every renewal and no way to export their data. The right answer depends on whether the capability
differentiates the business, how well products fit, and the full multi-year cost on both sides, including maintenance,
usage growth, delay and exit. This skill runs that evaluation and uses `scripts/tco_compare.py` for the money.

## Trigger Conditions

Activate this skill when the user:
- Decides between building a capability, buying SaaS/licensed software, adopting open source or partnering
- Questions an existing build or vendor (renewal, price rise, outgrown tool)
- Needs a TCO comparison or business case

Technology due diligence: [technology-stack-selector](../technology-stack-selector/SKILL.md). Multi-criteria scoring: [architecture-tradeoff-analyzer](../architecture-tradeoff-analyzer/SKILL.md).
Recording: [architecture-decision-record-writer](../architecture-decision-record-writer/SKILL.md).

## Classify First

| Capability type | Default | Why |
|-----------------|---------|-----|
| Core differentiator (why customers choose you) | Build (or buy-and-extend deeply) | Control, speed of change, competitive advantage |
| Supporting, business-specific | Buy if fit >= ~80%, else build lean | Avoid custom code without advantage |
| Commodity (auth, email, payments, monitoring, CI) | Buy or open source | Solved problems; maintenance is pure cost |

## Workflow

```
1. CLASSIFY  -> differentiator, supporting or commodity; Wardley evolution stage (references/evaluation-framework.md)
2. FIT       -> requirements vs candidates: must-haves, gaps, workarounds, integration effort
3. COST      -> python scripts/tco_compare.py --option "build: ..." --option "buy: ..." (references/tco-model.md)
4. DELAY     -> time to value per option x value per month
5. RISK      -> vendor viability, lock-in and exit, security/compliance, team capacity, key-person risk
6. HYBRID    -> buy + extend, open source + support contract, build on a platform
7. DECIDE    -> recommendation, revisit triggers (renewal date, usage threshold), ADR
```

## Script Findings (tco_compare.py)

| Code | Severity | Meaning |
|------|----------|---------|
| TC001 | warning | Cheapest and runner-up within 10% |
| TC002 | warning | Cheapest loses if one cost component is <= 30% higher |
| TC003 | info | Upfront-heavy option with little annual cost (maintenance missing?) |
| TC004 | info | Usage cost grows more than 3x over the horizon |

## Scripts

```bash
python scripts/tco_compare.py --years 5 --discount 8% --value-per-month 40k \
  --option "build: upfront=600k annual=180k escalator=4% delay=9" \
  --option "buy: upfront=80k annual=60k per-unit=12 units=2000 unit-growth=25% escalator=7% exit=150k"
```
Exit codes: 0 no warnings, 1 warnings, 2 bad arguments.

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| BB001 | high | Build cost without ongoing maintenance, on-call and upgrades |
| BB002 | high | Building a commodity capability without a strong reason |
| BB003 | medium | Vendor cost at today's usage only; no growth or escalators |
| BB004 | medium | No exit plan or exit cost; data export not verified |
| BB005 | medium | Fit assessed from marketing pages, not a trial with real scenarios |
| BB006 | low | Cost of delay ignored for slow build options |

## Output

Capability classification, fit/gap analysis, TCO comparison with sensitivity, risk assessment, recommendation with
hybrid options considered, and revisit triggers.

## Additional Resources

| File | Content |
|------|---------|
| [evaluation-framework.md](references/evaluation-framework.md) | Classification, fit/gap template, risk checklist, hybrid options, decision memo template, sources |
| [tco-model.md](references/tco-model.md) | Cost categories with typical ranges, estimating build effort, usage growth, discounting, worked example |
