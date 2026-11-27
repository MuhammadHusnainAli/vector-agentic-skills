---
name: non-functional-requirements-definer
description: "Define non-functional requirements (quality attributes) that are specific, measurable and testable instead of 'fast, secure and scalable': eliciting them with stakeholders, the ISO/IEC 25010 quality model as a checklist, quality attribute scenarios (source, stimulus, environment, artefact, response, measure), SLIs, SLOs and error budgets for availability and latency, performance, capacity, security, privacy, maintainability, operability and cost requirements, prioritising with utility trees, tracing NFRs to architecture decisions and fitness functions, and verifying them in tests and production. Ships slo_budget.py, which converts nines to downtime and error budgets, checks whether a chain of serial and redundant dependencies can meet the SLO, derives multiwindow burn-rate alert thresholds and tracks budget consumption. Reviews requirements for vague adjectives and SLOs above what dependencies allow. Use when writing or reviewing NFRs or SLOs."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Non-Functional Requirements Definer

"The system must be fast, highly available and secure" can't be designed for, tested or argued about. "Checkout p99 latency
under 400 ms at 3,000 requests per second, 99.95% monthly availability measured at the load balancer, recovery from a
zone failure within 5 minutes" can. Non-functional requirements drive architecture more than features do: they decide
between a monolith and services, one region or three, sync or async. This skill elicits them, writes them as measurable
scenarios and SLOs, checks they're achievable given the dependencies (`scripts/slo_budget.py`), and ties each one to a
test or fitness function.

## Trigger Conditions

Activate this skill when the user:
- Writes or reviews non-functional/quality requirements, SLAs or SLOs
- Needs availability, latency, scalability, security or compliance targets for a design
- Asks how many nines are achievable, or how to alert on an error budget

Trade-offs between attributes: [architecture-tradeoff-analyzer](../architecture-tradeoff-analyzer/SKILL.md). Continuous checks: [architecture-fitness-function-writer](../architecture-fitness-function-writer/SKILL.md).
Capacity: [capacity-estimation-calculator](../capacity-estimation-calculator/SKILL.md).

## Quality Attribute Scenario

| Part | Example |
|------|---------|
| Source | Customers on mobile networks |
| Stimulus | Submit checkout |
| Environment | Peak load (3,000 req/s), one AZ down |
| Artefact | Checkout API |
| Response | Order accepted or clear error |
| Measure | p99 < 400 ms; error rate < 0.1% |

## Workflow

```
1. ELICIT    -> stakeholders per attribute; ISO 25010 checklist (references/nfr-catalogue.md)
2. SCENARIOS -> one scenario per important attribute with numbers
3. PRIORITISE-> utility tree: business importance x architectural difficulty (H/M/L)
4. SLOs      -> SLIs, targets, windows; python scripts/slo_budget.py --slo 99.95 --part ... (references/slo-and-error-budgets.md)
5. FEASIBLE  -> composite availability vs target; capacity vs load; cost
6. TRACE     -> each NFR to decisions (ADRs), tests and fitness functions
7. VERIFY    -> load tests, chaos tests, security tests, production SLO dashboards and burn-rate alerts
```

## Script Findings (slo_budget.py)

| Code | Severity | Meaning |
|------|----------|---------|
| SB001 | warning | Dependencies can't deliver the SLO |
| SB002 | warning | Error budget already spent |
| SB003 | warning | Current burn rate exhausts the budget before the period ends |
| SB004 | info | 99.99%+ needs automated detection and recovery |

## Scripts

```bash
python scripts/slo_budget.py --slo 99.95                                   # downtime and alert thresholds
python scripts/slo_budget.py --slo 99.9 --period 28d --requests 120M       # request-based budget
python scripts/slo_budget.py --slo 99.95 --part lb=99.99 --part api=99.95x3 --part db=99.95 --part psp=99.9
python scripts/slo_budget.py --slo 99.9 --bad 52000 --total 40M --elapsed 12d --json
```
Exit codes: 0 no warnings, 1 warnings, 2 bad arguments.

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| NF001 | high | Unmeasurable adjectives (fast, scalable, secure, user-friendly) |
| NF002 | high | SLO higher than the dependency chain allows |
| NF003 | medium | Latency as averages instead of percentiles at a stated load |
| NF004 | medium | No environment/conditions (peak, degraded mode, data volume) |
| NF005 | medium | NFRs not traced to tests, fitness functions or monitoring |
| NF006 | low | Missing categories (operability, cost, accessibility, privacy) |

## Output

NFR catalogue as quality scenarios, utility tree, SLOs with error budgets and alerts, feasibility check, and traceability
to decisions and tests.

## Additional Resources

| File | Content |
|------|---------|
| [nfr-catalogue.md](references/nfr-catalogue.md) | ISO 25010 categories with example requirements, elicitation questions, utility tree, traceability, sources |
| [slo-and-error-budgets.md](references/slo-and-error-budgets.md) | SLIs, SLO windows, nines table, composite availability, error budget policy, burn-rate alerting |
