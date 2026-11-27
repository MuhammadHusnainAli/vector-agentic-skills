---
name: ddd-bounded-context-mapper
description: "Identify bounded contexts and draw the context map that shows how they relate, using strategic domain-driven design: subdomain classification (core, supporting, generic) to decide where to invest, finding context boundaries from language shifts, business capabilities and team ownership, the context map relationship patterns (partnership, shared kernel, customer-supplier, conformist, anticorruption layer, open host service, published language, separate ways, big ball of mud), upstream/downstream power dynamics, translation at boundaries, mapping contexts to teams, modules and services, and the Bounded Context Canvas. Produces a context map diagram (Mermaid or Context Mapper DSL) and canvases. Reviews models for one giant model shared by everyone, contexts split by technical layers, shared kernels that grow without governance, missing anticorruption layers around legacy and core subdomains outsourced to generic tools. Use when mapping a domain or deciding service and team boundaries."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# DDD Bounded Context Mapper

A bounded context is the boundary within which a model and its language are consistent. "Customer" in Sales (a lead with
a pipeline stage), Billing (an account with payment terms) and Support (a requester with tickets) are three models, and
forcing them into one produces a model nobody can change. The context map makes the relationships between those models
explicit: who depends on whom, who translates, and where integration is a partnership or a takeover. This skill finds
the contexts, classifies subdomains to guide investment, and draws the map.

## Trigger Conditions

Activate this skill when the user:
- Maps a business domain or starts strategic DDD
- Decides service, module or team boundaries
- Integrates with legacy systems or external providers and needs to protect their model
- Has one "shared" model that every team fights over

Discovery workshop: [event-storming-facilitator](../event-storming-facilitator/SKILL.md). Language: [ubiquitous-language-glossary-builder](../ubiquitous-language-glossary-builder/SKILL.md). Tactical design:
[ddd-aggregate-designer](../ddd-aggregate-designer/SKILL.md). Service sizing: [microservices-boundary-designer](../microservices-boundary-designer/SKILL.md).

## Subdomains

| Type | Definition | Investment |
|------|------------|------------|
| Core | Differentiates the business; complex, changing | Best people, rich models, build in-house |
| Supporting | Needed, specific to the business, not differentiating | Simpler models, build pragmatically or outsource |
| Generic | Solved problem (auth, invoicing, email) | Buy or use open source |

## Context Map Patterns

| Pattern | Relationship | Use when |
|---------|--------------|----------|
| Partnership | Two teams succeed or fail together, coordinate closely | Tightly linked goals, joint planning possible |
| Shared Kernel | Small shared model/code owned jointly | Overlap is small and stable; governance agreed |
| Customer-Supplier | Downstream needs drive upstream's backlog | Upstream willing to serve downstream |
| Conformist | Downstream adopts upstream's model as is | Upstream won't change, model is good enough |
| Anticorruption Layer (ACL) | Downstream translates upstream's model | Protect a core model from legacy/external models |
| Open Host Service | Upstream offers a well-defined protocol for many | Many consumers |
| Published Language | Shared, documented exchange format | Industry standards, events, public APIs |
| Separate Ways | No integration | Integration costs more than duplication |

## Workflow

```
1. DOMAIN    -> capabilities and subdomains (core/supporting/generic) (references/context-discovery.md)
2. LANGUAGE  -> where words change meaning -> candidate boundaries
3. CONTEXTS  -> name each, its responsibility, model and owner team; fill a canvas
4. RELATIONS -> upstream/downstream and pattern per pair; translation points
5. DRAW      -> context map (Mermaid / Context Mapper) (references/context-map-notation.md)
6. ALIGN     -> contexts to teams and deployables; flag conflicts (one team, many contexts; one context, many teams)
7. EVOLVE    -> revisit when language, teams or strategy change
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| BC001 | high | One enterprise-wide model shared across contexts |
| BC002 | high | Core domain model coupled to legacy/external models without an ACL |
| BC003 | medium | Contexts split by technical layer (UI context, DB context) |
| BC004 | medium | Shared kernel growing without joint ownership |
| BC005 | medium | Context owned by several teams, or boundaries ignoring team structure |
| BC006 | low | Generic subdomains built in-house with core-level effort |

## Output

Subdomain classification, context list with canvases, context map with relationship patterns, team alignment and
recommended integration per relationship.

## Additional Resources

| File | Content |
|------|---------|
| [context-discovery.md](references/context-discovery.md) | Heuristics for boundaries, Bounded Context Canvas, core domain charts, team alignment, sources |
| [context-map-notation.md](references/context-map-notation.md) | Mermaid and Context Mapper DSL examples, ACL design, worked e-commerce map |
