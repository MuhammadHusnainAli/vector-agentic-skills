# Review Process

## Reviewers by concern

| Concern | Reviewer |
|---------|----------|
| Domain correctness | Team lead / domain expert |
| Architecture fit | Architect or senior engineer from a neighbouring team |
| Security and privacy | Security engineer, privacy/legal for personal data |
| Reliability and operations | SRE / on-call owner |
| Data | Data platform / DBA for new stores or migrations |
| Cost | Engineering manager or FinOps for significant spend |

Name each reviewer and what they're asked to review; "everyone please look" gets no real review.

## Reviewer checklist

- [ ] Problem and goals clear and worth solving now
- [ ] Non-goals stated; scope matches the goals
- [ ] Requirements quantified; capacity estimate present
- [ ] Alternatives are real; the decision follows from the goals
- [ ] Failure modes: dependencies down, slow, returning bad data; retries and idempotency
- [ ] Data model and migration: backward compatible, reversible, backfill plan
- [ ] Security: authn/z, input validation, secrets, data exposure
- [ ] Observability: metrics, logs, traces, alerts, dashboards
- [ ] Rollout and rollback concrete
- [ ] Cost estimated
- [ ] Open questions have owners

## Comment etiquette

Prefix comments with intent: **blocking**, **question**, **suggestion**, **nit**. Blocking comments explain the risk and
what would resolve it.

## Decision

Async review for one week by default; a 30-60 minute meeting only to resolve blocking threads. Record the outcome
(approved, approved with changes, needs rework) and decisions as ADRs where they're architecturally significant.

## Lifecycle

Draft -> In review -> Approved -> Implemented (with a "what changed during implementation" note) or Abandoned (with the
reason). Keep docs in a searchable place (repo or wiki) indexed by system.

## Sources

Malte Ubl, "Design Docs at Google" (industrialempathy.com); Gergely Orosz, "Software Engineering RFC and Design Doc
Examples"; Will Larson, *Staff Engineer* (writing design docs); Squarespace and Uber engineering blogs on design reviews.
