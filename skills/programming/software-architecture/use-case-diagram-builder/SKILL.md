---
name: use-case-diagram-builder
description: "Build use case models that clarify scope and behaviour: identifying actors (primary, supporting, offstage) and user-goal level use cases, drawing UML use case diagrams with a clear system boundary as code (PlantUML, Mermaid workaround, draw.io), using include, extend and generalisation sparingly and correctly, and writing fully dressed use case specifications in Cockburn's style (stakeholders, guarantees, main scenario, extensions with failure handling) with goal levels (summary, user goal, subfunction). Covers deriving use cases from interviews or EventStorming and turning them into user stories and test cases. Includes templates and a worked example. Reviews models for functional decomposition, CRUD-per-entity diagrams, include/extend overuse and missing extensions. Use when scoping a system or documenting behaviour with use cases."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Use Case Diagram Builder

A use case diagram answers one question at a glance: who uses this system for what. The written use case answers the next
one: what happens step by step when they do, including everything that can go wrong. Teams misuse both. Diagrams
decompose functions into dozens of tiny ovals linked by `<<include>>` arrows. Specifications describe buttons instead of
intent and stop at the happy path. This skill models actors and user-goal use cases with a clear boundary, draws them as
code, and writes Cockburn-style specifications whose extensions cover the failures, ready to become stories and tests.

## Trigger Conditions

Activate this skill when the user:
- Scopes a system and wants actors and use cases
- Needs a UML use case diagram or written use case specifications
- Converts use cases into stories or test cases, or reviews an existing use case model

Stories: [user-story-writer](../user-story-writer/SKILL.md). Formal specs: [software-requirements-spec-writer](../software-requirements-spec-writer/SKILL.md). Interaction detail:
[sequence-diagram-generator](../sequence-diagram-generator/SKILL.md).

## Goal Levels (Cockburn)

| Level | Symbol | Meaning | Example |
|-------|--------|---------|---------|
| Summary | cloud/kite | Multi-session business goal | Manage customer subscriptions |
| User goal | sea level | One sitting, one actor achieves a goal of value | Renew subscription |
| Subfunction | fish/clam | Step inside a user goal | Validate payment card |
Diagrams and most specifications live at user-goal level; the "coffee-break test": would the actor be satisfied and go
for a coffee after doing it?

## Workflow

```
1. BOUNDARY  -> system name and what's inside; external systems outside
2. ACTORS    -> roles (not people or job titles), external systems as supporting actors
3. GOALS     -> user-goal use cases per actor (verb + noun: "Renew subscription")
4. DIAGRAM   -> boundary, actors, use cases; include/extend only where they clarify (references/diagram-and-notation.md)
5. SPECIFY   -> fully dressed or casual spec; main scenario 3-9 steps; extensions (references/use-case-specification.md)
6. DERIVE    -> stories (main flow + extension slices) and test cases (one per scenario path)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| UC001 | high | Main success scenario only; no extensions for failures |
| UC002 | medium | Functional decomposition: subfunction ovals chained with include |
| UC003 | medium | CRUD per entity ("Manage Customer", "Create Product") instead of actor goals |
| UC004 | medium | UI mechanics in steps ("clicks the blue button") instead of intent |
| UC005 | low | Actors named after people or job titles instead of roles; internal components as actors |
| UC006 | low | Diagram with more than ~15-20 use cases (split by subject area) |

## Output

Actor and use case list, diagram as code, use case specifications with extensions, derived stories and test cases, and
review findings.

## Additional Resources

| File | Content |
|------|---------|
| [diagram-and-notation.md](references/diagram-and-notation.md) | UML notation rules, include/extend/generalisation, PlantUML and Mermaid examples |
| [use-case-specification.md](references/use-case-specification.md) | Fully dressed template, worked example with extensions, deriving stories and tests, sources |
