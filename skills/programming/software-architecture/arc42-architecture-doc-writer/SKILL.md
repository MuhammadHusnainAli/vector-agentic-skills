---
name: arc42-architecture-doc-writer
description: "Write architecture documentation with the arc42 template that is useful rather than exhaustive: the 12 sections (introduction and goals, constraints, context and scope, solution strategy, building block view, runtime view, deployment view, crosscutting concepts, architecture decisions, quality requirements, risks and technical debt, glossary), what each must answer, how much to write for small vs large systems (arc42 lean and essential variants), combining arc42 with C4 diagrams and ADRs, quality scenarios, docs-as-code in AsciiDoc or Markdown with diagrams rendered in CI, ownership and review cadence, and onboarding-oriented reading paths. Includes section templates with prompts and examples. Reviews documents for filled-in boilerplate, missing quality goals, building blocks without responsibilities, no runtime scenarios, undocumented crosscutting concepts and stale content. Use when creating or improving architecture documentation for a system."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# arc42 Architecture Doc Writer

arc42 (Gernot Starke and Peter Hruschka) is a template that tells you which questions architecture documentation must
answer: what the system is for, what constrains it, how it's structured, how it behaves at runtime, where it runs, which
decisions shaped it, and what's risky. Teams go wrong by treating it as a form to fill, producing 80 pages of
boilerplate nobody reads. This skill writes the sections that matter for the system's size and audience, reuses C4
diagrams and ADRs instead of duplicating them, and keeps the documentation in the repository where it can stay current.

## Trigger Conditions

Activate this skill when the user:
- Documents a system's architecture or improves existing documentation
- Mentions arc42, or needs a structure for architecture docs
- Prepares documentation for onboarding, audits, handovers or reviews

Diagrams: [c4-model-diagram-generator](../c4-model-diagram-generator/SKILL.md), [sequence-diagram-generator](../sequence-diagram-generator/SKILL.md). Decisions: [architecture-decision-record-writer](../architecture-decision-record-writer/SKILL.md).
Quality requirements: [non-functional-requirements-definer](../non-functional-requirements-definer/SKILL.md).

## Sections and What They Answer

| # | Section | Answers | Lean version |
|---|---------|---------|--------------|
| 1 | Introduction and goals | What is it for? Top 3-5 quality goals? Stakeholders? | Required |
| 2 | Constraints | What can't we choose? (tech, org, legal) | Bullet list |
| 3 | Context and scope | What's inside, what's outside, which interfaces? | C4 System Context |
| 4 | Solution strategy | Key decisions and approaches in a page | Required |
| 5 | Building block view | Static structure, level by level | C4 Container (+ Components where complex) |
| 6 | Runtime view | Important scenarios as interactions | 2-4 sequence diagrams |
| 7 | Deployment view | Infrastructure and mapping | C4 Deployment |
| 8 | Crosscutting concepts | Security, persistence, error handling, logging, i18n, etc. | Only those with real decisions |
| 9 | Architecture decisions | Important decisions | Link to ADR log |
| 10 | Quality requirements | Quality tree and scenarios | Scenarios for top goals |
| 11 | Risks and technical debt | What could hurt us? | Ranked list |
| 12 | Glossary | Domain and technical terms | Link to ubiquitous language |

## Workflow

```
1. AUDIENCE  -> who reads it (new devs, ops, auditors, architects) and what they need; choose lean or full
2. GOALS     -> sections 1-3 first; they frame everything else (references/section-templates.md)
3. STRUCTURE -> sections 4-7 with C4 + sequence diagrams as code
4. CONCEPTS  -> section 8 for crosscutting rules developers must follow
5. LINK      -> section 9 to ADRs, 12 to glossary; avoid duplication
6. QUALITY   -> section 10 scenarios; section 11 risks with owners
7. MAINTAIN  -> docs-as-code, render in CI, owners per section, review per release (references/docs-as-code.md)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| A4001 | high | No quality goals; decisions can't be judged against anything |
| A4002 | medium | Template boilerplate left in or sections filled with generic text |
| A4003 | medium | Building blocks without responsibilities or interfaces |
| A4004 | medium | No runtime scenarios for critical flows |
| A4005 | medium | Crosscutting concepts (security, errors, persistence) undocumented |
| A4006 | low | Stale content: diagrams or versions not matching the system |

## Output

arc42 document (lean or full) in Markdown/AsciiDoc with diagrams as code, links to ADRs and glossary, owners and review
cadence, and findings for existing docs.

## Additional Resources

| File | Content |
|------|---------|
| [section-templates.md](references/section-templates.md) | Per-section prompts, examples and pitfalls; quality scenario format; risk table |
| [docs-as-code.md](references/docs-as-code.md) | Repository layout, AsciiDoc/Markdown, diagram rendering in CI, publishing, ownership, reading paths, sources |
