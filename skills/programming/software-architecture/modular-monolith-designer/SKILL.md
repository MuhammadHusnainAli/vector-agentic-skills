---
name: modular-monolith-designer
description: "Design and enforce a modular monolith: one deployable split into modules with real boundaries, so teams get most of the independence of microservices without the distributed-systems cost. Covers module boundaries from business capabilities, a public API per module (facades, contracts, events) with everything else internal, data ownership per module (schema per module, no cross-module joins or foreign keys), in-process events and the outbox for cross-module workflows, dependency rules checked in CI (import-linter, dependency-cruiser, ArchUnit, Go internal packages, Spring Modulith), testing modules in isolation, and when a module is ready to extract as a service. Ships module_coupling.py, which builds the module graph from Python, JS/TS, Java and Go imports and reports cycles, imports into another module's internals, Stable Dependencies violations and Martin's instability/abstractness metrics. Reviews for cycles, shared tables and a god 'common' module. Use when structuring or untangling a monolith."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Modular Monolith Designer

A modular monolith keeps one deployable and one database server but treats modules like services: each owns its data,
exposes a small public API, and hides everything else. It gives you fast refactoring, simple operations and in-process
transactions where they're legitimately needed, plus boundaries strong enough that a module can be extracted later
without archaeology. Without enforcement it decays into a big ball of mud within a year, so this skill designs the
boundaries and makes them checkable: `scripts/module_coupling.py` measures the graph, and the CI rules keep it clean.

## Trigger Conditions

Activate this skill when the user:
- Structures a new backend as modules, or untangles an existing monolith
- Considers microservices but has one team or limited platform maturity
- Has circular dependencies, a growing "common/utils" module or cross-module database joins
- Wants dependency rules enforced in CI

Splitting into services: [microservices-boundary-designer](../microservices-boundary-designer/SKILL.md), [monolith-to-microservices-planner](../monolith-to-microservices-planner/SKILL.md). Layer rules inside a
module: [clean-architecture-layer-reviewer](../clean-architecture-layer-reviewer/SKILL.md).

## Module Rules

```
src/
  billing/            module = business capability
    api/              public: facade, DTOs, published events  (others may import only this, or the module root)
    domain/           internal
    infrastructure/   internal (own tables/schema: billing.*)
  orders/
  catalog/
  shared/             tiny kernel: Money, IDs, clock. No business logic.
```
1. Import other modules only through their root or `api/` (public contracts).
2. No cycles between modules; dependencies point toward more stable modules.
3. Each module owns its tables (separate schema); no cross-module joins or foreign keys.
4. Cross-module workflows use events (in-process bus + outbox) or calls to public facades.
5. Rules run in CI; violations fail the build.

## Workflow

```
1. MEASURE   -> python scripts/module_coupling.py --root src [--prefix app.] (current graph, cycles, deep imports)
2. BOUNDARIES-> capabilities and data ownership (references/module-design.md)
3. API       -> facade + DTOs + events per module; move internals behind it
4. BREAK     -> cycles: invert with events/interfaces, merge, or move code (references/untangling-and-enforcement.md)
5. DATA      -> schema per module; replace joins with API calls or read models
6. ENFORCE   -> import-linter / dependency-cruiser / ArchUnit / Spring Modulith rules in CI
7. TRACK     -> rerun metrics per release; extract a module only when it has a reason to deploy alone
```

## Script Findings (module_coupling.py)

| Code | Severity | Meaning |
|------|----------|---------|
| MC001 | error | Dependency cycle between modules |
| MC002 | warning | Import into another module's internals (not its root or a public package) |
| MC003 | warning | Stable module depends on a less stable one |
| MC004 | info | Zone of pain (concrete, heavily used) or zone of uselessness |

## Scripts

```bash
python scripts/module_coupling.py --root src                                   # modules = src/*
python scripts/module_coupling.py --root src --prefix @/ --public api,contracts # TS path alias
python scripts/module_coupling.py --root src/main/java/com/acme/shop --prefix com.acme.shop. --json
python scripts/module_coupling.py --root internal --prefix github.com/acme/shop/internal/ --dot | dot -Tsvg > modules.svg
```
Test files are excluded unless `--include-tests`. Exit codes: 0 clean, 1 errors or warnings, 2 bad arguments.

## Output

Module map with ownership and public APIs, current metrics and violations, untangling plan, data separation steps, CI
rules, and extraction criteria.

## Additional Resources

| File | Content |
|------|---------|
| [module-design.md](references/module-design.md) | Boundaries, public APIs, data ownership, cross-module communication, testing, extraction readiness, sources |
| [untangling-and-enforcement.md](references/untangling-and-enforcement.md) | Breaking cycles, shrinking 'common', metrics interpretation, CI rules for Python, TS, Java, Go, .NET |
