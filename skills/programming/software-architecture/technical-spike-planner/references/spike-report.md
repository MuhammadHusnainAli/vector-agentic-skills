# Spike Report

## Template

```markdown
# Spike: <question>                     Dates, people, time box used: 3 of 3 days
## Question and decision
## Success criteria (defined before starting)
## Approach               setup, data, load, versions
## Findings               numbers, tables, graphs; surprises; what failed
## Answer                 yes / no / partially, with confidence (high/medium/low)
## Recommendation         option to choose; conditions
## Not tested             gaps and their risk
## Follow-up              stories with estimates, ADR link, next spike if any
## Artefacts              benchmark scripts, notes (spike code: deleted / archived branch)
```

## Worked example (summary)

Question: Postgres FTS at p95 < 150 ms for 2M products at 200 req/s with acceptable relevance.
Findings: GIN index on tsvector; p95 92 ms at 200 req/s, 310 ms at 600 req/s (CPU-bound); 43/50 reference queries judged
good; typo tolerance poor (pg_trgm helps, +40 ms p95).
Answer: yes for current load (high confidence); no for 3x growth without read replicas (medium).
Recommendation: Postgres FTS now; revisit OpenSearch when search traffic exceeds 400 req/s or typo tolerance becomes a
requirement (revisit trigger recorded in ADR-0031).
Follow-up: "Search products by keyword" (5 d), "Add trigram fallback for typos" (2 d), read replica capacity check.

## Disposing of spike code

Spike code optimises for learning, not quality. Delete it or archive it on a branch; rebuild properly in follow-up
stories with tests. Keep reusable benchmark scripts and data generators in the repo for re-running later.
