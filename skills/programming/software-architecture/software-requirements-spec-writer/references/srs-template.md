# SRS Template

```markdown
# Software Requirements Specification: <System>   Version 1.2 (baseline), date, approvers

1 Introduction
  1.1 Purpose            what the document is for and who signs it
  1.2 Scope              system name, what it does and does not do, business objectives
  1.3 Definitions        glossary, abbreviations
  1.4 References         contracts, regulations, standards, related documents
2 Overall description
  2.1 Product perspective  context diagram, interfaces to other systems
  2.2 Stakeholders and user classes
  2.3 Operating environment
  2.4 Constraints        regulatory, technical, organisational
  2.5 Assumptions and dependencies
3 Requirements
  3.1 Functional requirements (grouped by feature/capability)
  3.2 External interface requirements (user, hardware, software, communication)
  3.3 Non-functional requirements (performance, availability, security, privacy, usability, maintainability)
  3.4 Data requirements (entities, retention, quality)
  3.5 Compliance requirements
4 Verification            approach per requirement group
5 Appendices              use cases, models, traceability matrix, open issues
```

## Requirements table

| ID | Requirement | Type | Priority | Source | Rationale | Verification | Status |
|----|-------------|------|----------|--------|-----------|--------------|--------|
| INV-012 | When an invoice is issued, the portal shall assign a sequential number unique per legal entity and year. | Functional | Must | VAT directive art. 226 | Legal requirement | Test | Approved |
| INV-013 | The portal shall prevent changes to an issued invoice. | Functional | Must | Finance | Audit trail | Test | Approved |
| PERF-003 | The portal shall display an invoice list of up to 500 invoices within 2 s for 95% of requests at 100 concurrent users. | Performance | Should | Finance ops | Daily use | Test (load) | Approved |

IDs are stable (never reused); grouping prefixes by area help navigation.

## Traceability matrix

| Business need | Requirements | Design element | Tests |
|---------------|--------------|----------------|-------|
| BN-3 Legal invoicing | INV-012, INV-013 | Invoice service, numbering ADR-0009 | T-INV-012-01, T-INV-013-01 |
Tools: Jama, Polarion, DOORS, Codebeamer, or a spreadsheet/markdown + test IDs for smaller projects.
