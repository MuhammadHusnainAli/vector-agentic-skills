# Due Diligence

## Open source checklist

- [ ] Licence: permissive (MIT, Apache-2.0, BSD) vs copyleft (GPL, LGPL, MPL, AGPL network clause) vs source-available
      (SSPL, BSL/BUSL, Elastic License, Commons Clause): legal review for anything not permissive
- [ ] Licence history: recent changes (several infrastructure projects moved to source-available licences; forks such
      as OpenTofu, Valkey and OpenSearch appeared) and governance (foundation vs single vendor)
- [ ] Activity: releases in the last 6 months, issue response times, number of active maintainers (bus factor)
- [ ] Adoption: production users at your scale, ecosystem (libraries, integrations, managed offerings)
- [ ] Security: CVE history and response times, OpenSSF Scorecard, signed releases, SBOM
- [ ] Compatibility: semantic versioning discipline, upgrade path, LTS policy
- [ ] Documentation quality

## Vendor/SaaS checklist

- [ ] Fit to requirements (demo with your data), API completeness, limits and quotas
- [ ] Security and compliance: SOC 2 Type II, ISO 27001, data residency, subprocessors, DPA, SSO/SCIM, audit logs
- [ ] Reliability: published SLA, status history, incident communication
- [ ] Commercials: pricing model at 3x scale, contract length, price increase caps
- [ ] Vendor health: funding/profitability, customer base, roadmap
- [ ] Exit: data export format and completeness, API to extract everything, contract termination terms

## Lock-in and exit cost

| Lock-in source | Example | Mitigation |
|----------------|---------|------------|
| Proprietary APIs | Vendor-specific query language | Adapter layer; standard protocols where possible |
| Data gravity | TBs in a proprietary store | Regular exports, open formats |
| Skills | Team only knows the vendor tool | Document concepts, not just clicks |
| Contracts | Multi-year commitments | Shorter terms, exit clauses |
Estimate exit cost in engineer-months; accept lock-in deliberately where the value is high.

## Total cost

Licences + infrastructure + people (operate, upgrade, on-call) + migration + training, over 3 years; use
build-vs-buy-evaluator `tco_compare.py` for multi-year comparisons.
