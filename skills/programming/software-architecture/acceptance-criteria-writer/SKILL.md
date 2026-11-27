---
name: acceptance-criteria-writer
description: "Write acceptance criteria that remove ambiguity before coding starts and turn directly into tests: rule-based checklists vs Given/When/Then scenarios, Example Mapping to discover rules, examples and questions in a short conversation, concrete data in examples, covering happy paths, edge cases, errors, permissions, empty and boundary values, and non-functional criteria (performance, accessibility, security, analytics), keeping criteria about behaviour rather than UI implementation, scenario outlines with example tables, and automating them as executable specifications (Cucumber, SpecFlow/Reqnroll, Behave, Playwright, pytest-bdd). Includes templates, an edge-case checklist and before/after rewrites. Reviews criteria for vague words (fast, user-friendly, properly), UI-click scripts instead of behaviour, missing error and permission cases, untestable statements and criteria that restate the story. Use when writing or reviewing acceptance criteria or BDD scenarios."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Acceptance Criteria Writer

Acceptance criteria are the team's agreement about when a story is done. Written well, they surface the disagreements
before anyone writes code: what happens when the coupon is expired, who can see this report, what an empty state looks
like. They also become the tests. Written badly, they say "the feature works correctly and is user-friendly", or they
script every click so the UI can't change without rewriting them. This skill discovers the rules through Example
Mapping, writes criteria as concrete examples, covers edge and failure cases, and makes them executable.

## Trigger Conditions

Activate this skill when the user:
- Writes acceptance criteria or Given/When/Then scenarios for stories
- Runs refinement or Three Amigos sessions
- Wants BDD/executable specifications or reviews existing criteria

Stories themselves: [user-story-writer](../user-story-writer/SKILL.md). Formal requirements: [software-requirements-spec-writer](../software-requirements-spec-writer/SKILL.md).

## Two Formats

| Format | Use when | Example |
|--------|----------|---------|
| Rule checklist | Simple rules, few combinations | "Discount codes are case-insensitive" / "Expired codes show 'This code expired on <date>'" |
| Given/When/Then scenarios | Behaviour depends on state and sequence; will be automated | See below |

```gherkin
Rule: A discount code can be used once per customer

  Scenario: Second use of a single-use code is rejected
    Given customer "ana@example.com" has an order that used code "WELCOME10"
    When she applies "WELCOME10" to a new basket of 40.00 EUR
    Then the code is rejected with "You've already used this code"
    And the basket total stays 40.00 EUR
```

## Workflow

```
1. MAP       -> Example Mapping: story -> rules -> examples -> questions (15-25 min) (references/example-mapping-and-templates.md)
2. RULES     -> one rule per business decision; questions go to the product owner
3. EXAMPLES  -> concrete data per rule, including boundaries and failures
4. COVER     -> edge-case checklist: empty, max, invalid, permission, concurrency, time, NFRs (references/edge-cases-and-automation.md)
5. WRITE     -> checklist or Given/When/Then in domain language, no UI mechanics
6. AUTOMATE  -> scenarios as tests; keep step definitions thin over the application layer
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| AC001 | high | Untestable or vague criteria (fast, intuitive, properly, as expected) |
| AC002 | high | Only the happy path; no errors, permissions or boundaries |
| AC003 | medium | UI scripts (click, type, scroll) instead of behaviour |
| AC004 | medium | Abstract examples without concrete data |
| AC005 | medium | Criteria that restate the story or describe implementation |
| AC006 | low | One scenario testing many rules at once |

## Output

Example map, rules with concrete examples, acceptance criteria (checklist and/or Gherkin), open questions, and
automation notes.

## Additional Resources

| File | Content |
|------|---------|
| [example-mapping-and-templates.md](references/example-mapping-and-templates.md) | Example Mapping session, Gherkin style guide, scenario outlines, before/after rewrites |
| [edge-cases-and-automation.md](references/edge-cases-and-automation.md) | Edge-case checklist, NFR criteria, automation frameworks and step design, sources |
