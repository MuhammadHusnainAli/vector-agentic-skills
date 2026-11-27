---
name: clean-architecture-layer-reviewer
description: "Review and enforce layered architectures (Clean Architecture, Onion, Hexagonal, classic N-tier) so dependencies point inward and business rules stay free of frameworks: defining layers and their allowed dependencies, the Dependency Rule, entities vs use cases vs interface adapters vs frameworks and drivers, where DTOs, mappers, transactions, validation and logging belong, crossing boundaries with interfaces and dependency inversion, relaxed layering and vertical slices, and CI enforcement with ArchUnit, NetArchTest, import-linter, dependency-cruiser and eslint-plugin-boundaries. Ships layer_rules.py, which reads Python, JS/TS, Java and Go imports, assigns files to declared layers and reports outward dependencies, forbidden framework imports in inner layers, optional strict-layer skips and unlayered files with file:line. Reviews for ORM/web types in the domain and use cases returning HTTP responses. Use when reviewing or enforcing layer boundaries."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Clean Architecture Layer Reviewer

Layered architectures share one rule: source dependencies point inward, toward the business rules. Folders called
`domain` and `infrastructure` don't make an architecture; the imports do. One `from sqlalchemy import ...` in an entity,
one use case returning a `JSONResponse`, and the layers are decorative. This skill reviews where the boundaries actually
are, explains what belongs in each layer, and enforces the rules mechanically. `scripts/layer_rules.py` checks the
whole codebase, and CI rules keep it that way.

## Trigger Conditions

Activate this skill when the user:
- Asks for a Clean/Onion/Hexagonal/N-tier architecture review
- Wants to know where something belongs (DTOs, mappers, validation, transactions, repositories)
- Needs layer rules enforced in CI
- Has framework types leaking into business logic

Refactoring toward ports and adapters: [hexagonal-architecture-refactorer](../hexagonal-architecture-refactorer/SKILL.md). Module boundaries (vertical):
[modular-monolith-designer](../modular-monolith-designer/SKILL.md). Patterns inside layers: [design-pattern-selector](../design-pattern-selector/SKILL.md).

## Layers and the Dependency Rule

```
  frameworks & drivers   (web framework, DB, UI, devices, external APIs)        main/, config/
  interface adapters     (controllers, presenters, gateways, repository impls)  adapters/, infrastructure/, web/
  application            (use cases, ports, application services, DTOs)        application/, usecases/
  domain                 (entities, value objects, domain services, events)    domain/
        dependencies point down this list (inward) only
```

## Workflow

```
1. DECLARE   -> layers inner to outer and their folders; frameworks forbidden per layer
2. CHECK     -> python scripts/layer_rules.py --root src [--prefix app.] --forbid domain=sqlalchemy,fastapi
3. CLASSIFY  -> each violation: move code, invert dependency (interface in inner layer), or map at the boundary
4. PLACEMENT -> settle where DTOs, mappers, validation, transactions, logging live (references/layer-responsibilities.md)
5. ENFORCE   -> CI rule set for the stack (references/enforcement-rules.md); baseline existing violations, block new ones
6. PRAGMATISM-> relax where layering adds no value (CRUD slices, read paths)
```

## Script Findings (layer_rules.py)

| Code | Severity | Meaning |
|------|----------|---------|
| LR001 | error | Inner layer imports an outer layer |
| LR002 | error | Layer imports a forbidden external package |
| LR003 | warning | With `--strict`, a layer skips the next inner layer |
| LR004 | info | Files that belong to no layer |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| CA001 | high | Domain/application imports framework, ORM, HTTP or SDK types |
| CA002 | high | Use cases return or accept transport types (HTTP request/response, ORM rows) |
| CA003 | medium | Repository interfaces defined in infrastructure instead of the inner layer |
| CA004 | medium | Business rules in controllers, presenters or repository implementations |
| CA005 | medium | Layer rules not enforced in CI |
| CA006 | low | Ceremony without benefit: mappers and interfaces for trivial CRUD |

## Scripts

```bash
python scripts/layer_rules.py --root src                                            # default layers
python scripts/layer_rules.py --root src --prefix @/ --forbid domain=@nestjs,typeorm,express
python scripts/layer_rules.py --root src/main/java/com/acme --prefix com.acme. \
  --layer domain --layer application=app --layer adapters=adapter,web --layer main=config --strict --json
```
Exit codes: 0 clean, 1 errors or warnings, 2 bad arguments.

## Output

Layer map, violations with file:line and fix per violation, placement decisions, CI rules for the stack and a plan to
burn down existing violations.

## Additional Resources

| File | Content |
|------|---------|
| [layer-responsibilities.md](references/layer-responsibilities.md) | What belongs where: DTOs, mappers, validation, transactions, errors, logging; boundary crossing; variations; sources |
| [enforcement-rules.md](references/enforcement-rules.md) | ArchUnit, NetArchTest, import-linter, dependency-cruiser, eslint-plugin-boundaries, Go; baselining |
