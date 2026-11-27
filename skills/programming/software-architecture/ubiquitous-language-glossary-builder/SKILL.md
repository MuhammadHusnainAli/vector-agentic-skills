---
name: ubiquitous-language-glossary-builder
description: "Build and maintain a ubiquitous language glossary per bounded context so business people, documentation and code use the same words with the same meaning: harvesting terms from interviews, EventStorming boards, support tickets and existing code, writing precise definitions with examples, counter-examples, rules, synonyms to avoid and lifecycle states, recording the same word meaning different things in different contexts, resolving conflicts with domain experts, linking terms to code identifiers, events and APIs, keeping the glossary in the repository next to the code, and checking code and docs for drift (banned synonyms, technical jargon in domain code). Includes a glossary template, entry examples and a term-conflict workflow. Reviews models for one global glossary across contexts, vague definitions, synonyms used interchangeably, code names that differ from business names and glossaries nobody updates. Use when establishing or cleaning up domain terminology."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Ubiquitous Language Glossary Builder

When the business says "policy", support says "contract", the database says `agreement` and the code says
`InsuranceProductInstance`, every conversation needs translation, and every translation is a chance for a bug. A
ubiquitous language is the shared vocabulary of one bounded context, used in conversation, documents, tests and code
alike. This skill builds the glossary from real sources, writes definitions precise enough to settle disputes, keeps one
glossary per context, and wires it into the codebase so drift becomes visible.

## Trigger Conditions

Activate this skill when the user:
- Starts DDD in a domain or onboards people to a complex domain
- Has terminology confusion between teams, or code names that don't match business terms
- Wants a glossary that stays current and connected to code

Context boundaries: [ddd-bounded-context-mapper](../ddd-bounded-context-mapper/SKILL.md). Discovery workshops: [event-storming-facilitator](../event-storming-facilitator/SKILL.md).

## Entry Template

```markdown
### Policy  (context: Underwriting)
**Definition:** A binding agreement to insure a specific risk for a period, created when a Quote is accepted and paid.
**Example:** Home policy HP-2026-00042 covering 12 Elm St from 1 Jan to 31 Dec 2026.
**Not:** a Quote (not binding) or a Product (the template a Policy is created from).
**Rules:** Exactly one active Policy per insured risk; changes create Endorsements, never edits.
**States:** Draft -> Active -> (Lapsed | Cancelled | Expired)
**Avoid:** contract, agreement, plan
**Code:** `underwriting.Policy`, events `PolicyIssued`, `PolicyCancelled`; API `/policies`
**Owner:** Underwriting team; expert: J. Ortiz (Head of Underwriting)
```

## Workflow

```
1. SOURCES   -> interviews, EventStorming stickies, tickets, contracts, UI labels, code identifiers (references/glossary-process.md)
2. CANDIDATES-> extract nouns/verbs/events; cluster synonyms; mark context
3. DEFINE    -> definition, example, counter-example, rules, states, avoid-list, code mapping
4. CONFLICTS -> same word, different meaning: split by context; disputes resolved with experts and recorded
5. CODE      -> rename identifiers to match; events and APIs use glossary terms
6. MAINTAIN  -> glossary in the repo (docs/glossary/<context>.md), reviewed in PRs; drift checks (references/keeping-it-alive.md)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| UL001 | high | One global glossary forcing a single meaning across contexts |
| UL002 | medium | Definitions without examples/counter-examples (vague, circular) |
| UL003 | medium | Synonyms used interchangeably in code and docs |
| UL004 | medium | Code identifiers differ from business terms without a recorded reason |
| UL005 | low | Glossary outside the repository, not updated with changes |

## Output

Glossary per bounded context in the template, conflict log with decisions, code rename list, and a maintenance and drift
check setup.

## Additional Resources

| File | Content |
|------|---------|
| [glossary-process.md](references/glossary-process.md) | Harvesting terms, writing definitions, resolving conflicts, cross-context terms, examples |
| [keeping-it-alive.md](references/keeping-it-alive.md) | Repo layout, PR reviews, banned-synonym checks, linking to code and events, onboarding use, sources |
