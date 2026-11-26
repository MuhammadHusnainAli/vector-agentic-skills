# Evaluation Framework

## Wardley evolution

Genesis (novel, uncertain) -> Custom-built -> Product (+rental) -> Commodity (+utility). Build in genesis/custom stages
when it differentiates; buy products and use utilities for everything further right. Building something that's already a
commodity (email delivery, object storage, auth) rarely pays off.

## Fit/gap template

| Requirement | Priority | Vendor A | Vendor B | Open source C | Build |
|-------------|----------|----------|----------|---------------|-------|
| SSO via SAML/OIDC | Must | Yes | Yes (enterprise tier) | Plugin | 3 weeks |
| EU data residency | Must | Yes | No | Self-hosted | Yes |
| Custom approval workflows | Should | Partial (scripts) | Yes | No | 6 weeks |
| API for all objects | Should | Yes | Read-only | Yes | Yes |
Trial vendors against 3-5 real scenarios with real data before scoring.

## Risk checklist

- Vendor: financial health, customer base, roadmap alignment, acquisition risk, support quality
- Lock-in: proprietary data model, export completeness, integration depth, contract term
- Security/compliance: certifications, data processing terms, subprocessors, incident history
- Build: team capacity and opportunity cost, key-person risk, long-term ownership
- Open source: licence, maintainer health, security response, who runs it

## Hybrid options

| Option | Fits |
|--------|------|
| Buy and extend (APIs, webhooks, plugins) | Product covers the core; differentiating logic stays yours |
| Open source + commercial support | Control and exit freedom with someone to call |
| Build on a platform (workflow engine, low-code, headless CMS) | Custom behaviour without building infrastructure |
| Buy now, build later | Time to market now; revisit when scale or differentiation justifies it |

## Decision memo

Problem, capability classification, options, fit/gap summary, TCO (NPV, crossover, sensitivity), risks, recommendation,
revisit triggers (renewal date, usage level, missing feature), owner.

## Sources

Simon Wardley, *Wardley Maps*; Gartner pace-layered application strategy (systems of record/differentiation/innovation);
Martin Fowler, "Utility vs Strategic Dichotomy"; Thoughtworks Technology Radar on build vs buy.
