# Matrix Practice

## Honest criteria

- Derive criteria from the decision's drivers (quality scenarios, constraints, costs), not from the favourite option's
  strengths.
- Make them independent: "performance" and "latency" and "throughput" triple-count one concern.
- Use knock-outs (`must>=N`) for hard constraints (compliance, must run on-prem) instead of heavy weights.
- 5-8 weighted criteria is usually enough.

## Weights

Agree weights with stakeholders before anyone scores. Techniques: 100 points distributed, pairwise comparison (AHP-lite),
or MoSCoW mapped to weights. Record the rationale for each weight.

## Scoring rubric (0-5)

| Score | Meaning |
|-------|---------|
| 0 | Fails / not supported |
| 1 | Poor: major workaround needed |
| 2 | Weak: works with significant limits |
| 3 | Adequate: meets the requirement |
| 4 | Good: meets it with margin |
| 5 | Excellent: clearly best in class for this need |

Each cell cites evidence: benchmark result, spike outcome, documentation, reference customer, team experience.

## Bias traps

| Trap | Countermeasure |
|------|----------------|
| Anchoring on the favourite | Score criteria row by row (all options per criterion), not column by column |
| Weight tuning | Freeze weights first; record changes with reasons |
| Groupthink | Silent individual scoring, then discuss differences |
| False precision | Report percentages rounded; treat < 5% gaps as ties |
| Sunk cost | "Evolve current" is an option scored on the same criteria |

## Worked example

`db_choice.csv`: PostgreSQL 86%, MongoDB 74%, DynamoDB 60%. Sensitivity shows MongoDB would need "write scalability"
weight to rise from 3 to 13 to tie: the ranking is robust. If write scalability truly dominated, the drivers changed and
the analysis should be redone, not tweaked.

## Sources

Rick Kazman, Mark Klein, Paul Clements, "ATAM: Method for Architecture Evaluation" (SEI, 2000); Len Bass et al.,
*Software Architecture in Practice*; Neal Ford and Mark Richards, *Fundamentals of Software Architecture* (trade-offs);
Jeff Bezos, 2015 shareholder letter (one-way and two-way doors).
