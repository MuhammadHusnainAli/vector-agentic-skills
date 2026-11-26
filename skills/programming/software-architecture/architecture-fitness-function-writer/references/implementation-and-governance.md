# Implementation and Governance

## Where each runs

| Stage | Good for | Budget |
|-------|----------|--------|
| Pre-commit / IDE | Fast static rules (lint, secrets) | Seconds |
| PR CI | Dependency/layer rules, API diffs, unit-level performance, licence and CVE scans | Minutes |
| Nightly | Load tests, full integration, chaos in staging | Hours |
| Pre-deploy | Smoke tests, policy checks on infrastructure plans | Minutes |
| Production (continuous) | SLOs, burn rates, cost, synthetic checks, drift detection | Always on |

## Baselining legacy violations

- Record current violations (ArchUnit `FreezingArchRule`, a JSON baseline from layer_rules/module_coupling, eslint
  `--max-warnings`) and fail only on new ones.
- Set a burn-down target per quarter; show the trend on a dashboard.
- Remove the baseline when it reaches zero, so the rule becomes strict.

## Avoiding flaky gates

- Performance gates in dedicated, consistent environments; compare against a baseline with tolerance (e.g. +10%) rather
  than tight absolute numbers; repeat runs and use percentiles.
- Quarantine flaky checks with an owner and a deadline instead of letting teams learn to ignore red builds.

## Ownership

Each fitness function: owner team, linked ADR/NFR, threshold rationale, runbook ("if this fails, do X"), review date.

## Governance without review boards

Architecture rules live as code next to the systems; teams get fast feedback in CI; architects curate the rule set and
review exceptions (ADRs) instead of approving every change. Dashboards show compliance per service (Backstage scorecards,
Cortex, OpsLevel).

## Sources

Neal Ford, Rebecca Parsons, Patrick Kua, Pramod Sadalage, *Building Evolutionary Architectures* (2nd ed., 2022);
ArchUnit user guide; Thoughtworks Technology Radar (architectural fitness functions: adopt).
