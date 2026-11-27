---
name: architecture-fitness-function-writer
description: "Write architecture fitness functions: automated, objective checks that an architectural characteristic still holds as the system evolves (evolutionary architecture). Covers deriving fitness functions from quality requirements and ADRs, the taxonomy (atomic vs holistic, triggered vs continuous, static vs dynamic, automated vs manual), and concrete implementations: dependency, layering and coupling rules (ArchUnit, import-linter, dependency-cruiser), API compatibility checks (OpenAPI/protobuf diffs), performance budgets in CI (k6 thresholds, Lighthouse CI, bundle size), SLO-based production checks, security and licence scans, infrastructure policy as code (OPA/Conftest, Checkov), chaos experiments, and data-quality checks; plus where each runs (pre-commit, CI, nightly, production), baselining legacy violations and governance dashboards. Reviews fitness functions for vague assertions, ignored failures and flaky gates. Use when protecting architecture decisions with automated checks."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Architecture Fitness Function Writer

Architecture decisions decay quietly. A shortcut import here, a synchronous call there, a dependency with a bad licence,
an endpoint that got 40% slower, and a year later the architecture described in the ADRs no longer exists. Fitness
functions (Ford, Parsons and Kua, *Building Evolutionary Architectures*) turn each important characteristic into an
automated check that fails the build or raises an alert when it's violated. This skill derives them from requirements and
decisions, implements them with standard tools, decides where each runs, and baselines legacy violations so teams can
adopt them without a big-bang clean-up.

## Trigger Conditions

Activate this skill when the user:
- Wants to enforce architecture rules, quality requirements or ADR decisions automatically
- Sets up CI checks for dependencies, layering, API compatibility, performance or security
- Asks about evolutionary architecture or architecture governance without review boards

Sources of rules: [non-functional-requirements-definer](../non-functional-requirements-definer/SKILL.md), [architecture-decision-record-writer](../architecture-decision-record-writer/SKILL.md). Ready-made checks:
[modular-monolith-designer](../modular-monolith-designer/SKILL.md) (`module_coupling.py`), [clean-architecture-layer-reviewer](../clean-architecture-layer-reviewer/SKILL.md) (`layer_rules.py`),
[rest-api-versioning-strategist](../../backend-apis/rest-api-versioning-strategist/SKILL.md) (`openapi_diff.py`).

## Taxonomy

| Dimension | Options | Example |
|-----------|---------|---------|
| Scope | Atomic (one characteristic) vs holistic (combined) | Layer rule vs "latency under load during a zone failure" |
| Cadence | Triggered (on commit/deploy) vs continuous (production) | CI test vs SLO burn alert |
| Result | Static (pass/fail threshold) vs dynamic (relative to baseline) | No cycles vs latency within 10% of last release |
| Execution | Automated vs manual | Most should be automated; manual for legal reviews |

## Workflow

```
1. SOURCE    -> list characteristics that matter (NFRs, ADRs, risks) (references/fitness-function-catalogue.md)
2. MEASURE   -> objective metric and threshold for each; avoid "code should be clean"
3. IMPLEMENT -> pick the tool; write the check as code
4. PLACE     -> pre-commit, PR CI, nightly, pre-deploy, production (references/implementation-and-governance.md)
5. BASELINE  -> freeze existing violations; fail only on new ones; burn-down target
6. OWN       -> each function has an owner, a linked ADR/NFR and a runbook for failures
7. REVIEW    -> quarterly: thresholds still right? rules still wanted?
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FF001 | high | Important ADR/NFR with no automated check |
| FF002 | medium | Vague or unmeasurable assertion |
| FF003 | medium | Flaky performance gate (noisy environment, no statistical threshold) |
| FF004 | medium | Failing checks routinely bypassed; no owner or runbook |
| FF005 | low | Legacy violations block adoption (no baseline/freeze) |
| FF006 | low | Rules never revisited as the architecture evolves |

## Output

Fitness function catalogue mapped to NFRs/ADRs, implementations per tool, pipeline placement, baselines, ownership and
dashboard.

## Additional Resources

| File | Content |
|------|---------|
| [fitness-function-catalogue.md](references/fitness-function-catalogue.md) | Characteristic -> metric -> tool -> threshold catalogue with code examples |
| [implementation-and-governance.md](references/implementation-and-governance.md) | Pipeline placement, baselining, flaky gates, dashboards, governance without review boards, sources |
