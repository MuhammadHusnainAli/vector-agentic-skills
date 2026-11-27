---
name: c4-model-diagram-generator
description: "Create C4 model architecture diagrams (System Context, Container, Component, and supporting Dynamic and Deployment views) that communicate clearly to the intended audience, as diagrams-as-code in Structurizr DSL, PlantUML C4, Mermaid C4 or D2: choosing which levels a system needs, abstractions done right (a container is a deployable or data store, not a Docker container), notation rules (every element has a type, technology and responsibility; every arrow has a label and direction; a key/legend; titles), modelling vs diagramming with a single model and many views, keeping diagrams in the repository and in sync, and review against the C4 checklist. Reviews diagrams for mixed abstraction levels, unlabelled arrows, missing technology, ambiguous boxes, missing legends, Component diagrams for everything and diagrams that drift from code. Use when documenting a system's architecture visually."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# C4 Model Diagram Generator

Most architecture diagrams are boxes and lines that mean something different to each reader: is that box a service, a
library, a server or a team? Is the arrow a call, a data flow or a dependency? Simon Brown's C4 model fixes the
vocabulary with a small set of abstractions (person, software system, container, component) and zoom levels, each for a
different audience. This skill produces C4 diagrams as code, so they're versioned and diffable, chooses the levels a
system actually needs, and reviews them against the notation rules that make them readable without a presenter.

## Trigger Conditions

Activate this skill when the user:
- Needs architecture diagrams for documentation, onboarding, reviews or design docs
- Asks for C4, Structurizr, PlantUML C4, Mermaid C4 or D2 diagrams
- Has diagrams nobody understands or that drift from the system

Other diagram types: [sequence-diagram-generator](../sequence-diagram-generator/SKILL.md), [mermaid-diagram-writer](../mermaid-diagram-writer/SKILL.md). Full documentation structure:
[arc42-architecture-doc-writer](../arc42-architecture-doc-writer/SKILL.md).

## Levels

| Level | Shows | Audience | Usually needed? |
|-------|-------|----------|-----------------|
| 1 System Context | The system, its users and the external systems it talks to | Everyone, including non-technical | Always |
| 2 Container | Deployable/runnable units and data stores inside the system, with technologies and protocols | Technical people, ops | Almost always |
| 3 Component | Major components inside one container | Developers of that container | Only for complex containers |
| 4 Code | Classes/tables | Developers | Rarely; generate from code if at all |
| Dynamic | Numbered interactions for one use case | Developers, reviewers | For important flows |
| Deployment | Containers mapped to infrastructure (nodes, regions, clusters) | Ops, SRE | For production setups |
| System Landscape | All systems in the organisation | Architects, leadership | Enterprise view |

## Workflow

```
1. AUDIENCE  -> who reads it and what question it answers; pick levels (table)
2. INVENTORY -> people, software systems, containers (name, technology, responsibility), relationships (purpose, protocol)
3. MODEL     -> one model, many views (Structurizr DSL preferred) (references/c4-notation-and-dsl.md)
4. RENDER    -> Structurizr, PlantUML C4, Mermaid C4 or D2 per tooling (references/diagram-examples.md)
5. REVIEW    -> C4 checklist: titles, legends, labels, technology, single abstraction level
6. MAINTAIN  -> diagrams in the repo, rendered in CI, reviewed with architecture changes
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| C4001 | high | Mixed abstraction levels in one diagram (servers next to classes next to teams) |
| C4002 | medium | Unlabelled or bidirectional arrows ("uses" without what/how) |
| C4003 | medium | Elements without type, technology or responsibility text |
| C4004 | medium | No title or key/legend; colours/shapes unexplained |
| C4005 | low | Component diagrams for simple containers (maintenance without value) |
| C4006 | low | Diagrams as images only (not as code), drifting from reality |

## Output

Diagrams as code for the chosen levels, rendered or ready to render, element and relationship inventory, and review
findings for existing diagrams.

## Additional Resources

| File | Content |
|------|---------|
| [c4-notation-and-dsl.md](references/c4-notation-and-dsl.md) | Abstractions, notation checklist, Structurizr DSL model with views, tooling comparison, sources |
| [diagram-examples.md](references/diagram-examples.md) | Same system in Mermaid C4, PlantUML C4 and D2; dynamic and deployment views |
