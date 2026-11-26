# Section Templates

## 1. Introduction and goals

```markdown
## 1.1 Requirements overview
Online Shop lets customers browse a catalogue of 2M products, check out and track orders. (Link to product docs.)
## 1.2 Quality goals
| Priority | Goal | Scenario |
|----------|------|----------|
| 1 | Availability | Checkout available 99.95% monthly |
| 2 | Performance | Product pages p95 < 300 ms at 5k req/s |
| 3 | Modifiability | A new payment method ships in < 2 weeks |
## 1.3 Stakeholders
| Role | Expectations |
```

## 2. Constraints

Technical (must run on AWS, Java 21 standard), organisational (two teams, quarterly releases for partner APIs), legal
(PCI DSS scope, GDPR data residency in the EU).

## 3. Context and scope

Business context (partners, users, data exchanged) and technical context (channels, protocols) as a C4 System Context
diagram plus an interface table.

## 4. Solution strategy

Half a page: technology choices, top-level decomposition, approaches to reach each quality goal ("Availability: stateless
services across 3 AZs, async order processing via Kafka").

## 5. Building block view

Level 1 = containers (whitebox of the system); level 2 = components of complex containers. For each block:
responsibility, interfaces, owner, location in the repo. Blackbox description first, whitebox when needed.

## 6. Runtime view

Scenarios: the most important use cases, startup/shutdown, error and failover paths. Sequence diagrams with short prose.

## 7. Deployment view

Environments, nodes, regions, scaling, mapping of containers to infrastructure; link to IaC.

## 8. Crosscutting concepts

Only concepts with real decisions: domain model, security (authn/z), persistence and transactions, error handling,
logging and observability, configuration, i18n, testability. Each concept: the rule, the reason, an example.

## 10. Quality scenarios

| ID | Quality | Source / stimulus | Environment | Response | Measure |
|----|---------|-------------------|-------------|----------|---------|
| Q1 | Availability | One AZ fails | Peak traffic | Traffic served from remaining AZs | No checkout errors > 1 min |

## 11. Risks and technical debt

| Risk/debt | Impact | Probability | Mitigation | Owner |
|-----------|--------|-------------|------------|-------|

## Pitfalls

Copying the template's help text; documenting what the code already says; one huge diagram; no dates/versions.
