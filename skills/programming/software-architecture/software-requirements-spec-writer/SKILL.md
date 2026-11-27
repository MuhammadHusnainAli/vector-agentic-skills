---
name: software-requirements-spec-writer
description: "Write software requirements specifications (SRS) when a project needs a formal, reviewable contract (regulated, contracted, safety-related or certified systems): structure following ISO/IEC/IEEE 29148 (purpose, scope, stakeholders, context, constraints, functional and non-functional requirements, interfaces, data, verification), writing individual requirements that are necessary, unambiguous, singular, feasible, verifiable and traceable, EARS patterns for requirement statements, unique IDs and attributes (priority, source, rationale, verification method), traceability from business needs to tests, change control and baselines, and keeping an SRS lean alongside agile backlogs. Includes a template, EARS cheat sheet and quality checklist. Reviews specs for bundled 'shall' statements, vague terms and missing verification methods. Use when writing or reviewing a formal requirements specification."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Software Requirements Spec Writer

Not every project can run on stories alone. A medical device, a public-sector tender, a fixed-price contract with a
vendor, or a system that must pass certification needs a specification that people sign, test against and change only
through a controlled process. An SRS earns its cost when every requirement is a single, testable statement with an ID, a
source and a verification method. It wastes money when it's 200 pages of "the system shall be user-friendly and
robust". This skill writes SRS documents to ISO/IEC/IEEE 29148, phrases requirements with EARS, and builds the
traceability that audits ask for.

## Trigger Conditions

Activate this skill when the user:
- Needs a formal SRS for a contract, tender, regulated or safety-related system
- Writes or reviews "shall" requirements, a requirements baseline or traceability matrix
- Converts an informal backlog into a specification (or the reverse)

Agile stories: [user-story-writer](../user-story-writer/SKILL.md), [acceptance-criteria-writer](../acceptance-criteria-writer/SKILL.md). Quality requirements: [non-functional-requirements-definer](../non-functional-requirements-definer/SKILL.md).
Use cases: [use-case-diagram-builder](../use-case-diagram-builder/SKILL.md).

## EARS Patterns

| Pattern | Template | Example |
|---------|----------|---------|
| Ubiquitous | The <system> shall <response> | The portal shall store invoices for 10 years. |
| Event-driven | When <trigger>, the <system> shall <response> | When a payment fails, the portal shall notify the account owner by email within 5 minutes. |
| State-driven | While <state>, the <system> shall <response> | While the account is suspended, the portal shall reject new orders. |
| Unwanted behaviour | If <condition>, then the <system> shall <response> | If the tax service does not respond within 2 s, then the portal shall use the cached tax rate and flag the invoice. |
| Optional feature | Where <feature is included>, the <system> shall <response> | Where SSO is enabled, the portal shall authenticate users via the customer's SAML IdP. |
| Complex | Combinations of the above | While in maintenance mode, when an admin logs in, the portal shall show the maintenance banner. |

## Workflow

```
1. SCOPE     -> purpose, scope, stakeholders, context diagram, constraints, assumptions (references/srs-template.md)
2. ELICIT    -> sources: stakeholders, regulations, contracts, existing systems; record source per requirement
3. WRITE     -> one requirement per statement, EARS form, unique ID
4. ATTRIBUTES-> priority, rationale, source, verification method (test, analysis, inspection, demonstration)
5. QUALITY   -> 29148 characteristics checklist (references/requirement-quality.md)
6. TRACE     -> need -> requirement -> design -> test matrix
7. BASELINE  -> review, sign-off, version; change control with impact analysis
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| RS001 | high | Requirement not verifiable (vague terms, no measure) |
| RS002 | high | Several requirements in one statement ("and", "or", lists) |
| RS003 | medium | Design or implementation stated as requirement without a constraint reason |
| RS004 | medium | Missing ID, source, priority or verification method |
| RS005 | medium | Unwanted-behaviour cases (failures, invalid input) not specified |
| RS006 | low | Inconsistent terms; no glossary |

## Output

SRS document in the template, requirements table with attributes, traceability matrix, open issues list and review
findings.

## Additional Resources

| File | Content |
|------|---------|
| [srs-template.md](references/srs-template.md) | ISO/IEC/IEEE 29148-aligned outline with prompts, requirements table format, traceability matrix |
| [requirement-quality.md](references/requirement-quality.md) | Quality characteristics, vague-word list, rewrites, change control, lean SRS with agile, sources |
