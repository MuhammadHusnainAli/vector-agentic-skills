---
name: anti-pattern-detector
description: "Find and prioritise design and architecture anti-patterns in a codebase, with evidence and a fix for each: code-level (god class, feature envy, shotgun surgery, primitive obsession, long parameter lists, anaemic domain model, boolean flags, temporal coupling), design-level (singleton abuse, service locator, inheritance for reuse, leaky abstractions, golden hammer) and architecture-level (big ball of mud, distributed monolith, shared database, chatty services, cyclic dependencies, god service, lava flow, vendor lock-in by accident). Uses measurable signals (size, churn, change coupling, fan-in/fan-out, cycles) and hotspot analysis (complexity x change frequency) to rank what to fix first, and maps each smell to the refactoring that removes it. Reviews pull requests and repositories, distinguishing real harm from style preferences. Use when assessing code health, planning refactoring or reviewing a design."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Anti-Pattern Detector

Every codebase has smells; the job is to find the ones that cost money. A 3,000-line class nobody touches is ugly and
cheap. A 400-line class changed in every sprint, coupled to six others, is where bugs and slow delivery come from. This
skill detects anti-patterns at the code, design and architecture levels with concrete evidence, ranks them by hotspot
(complexity times churn), and pairs each with the refactoring that removes it, so the output is a prioritised plan
rather than a lecture.

## Trigger Conditions

Activate this skill when the user:
- Asks for a code health, design or architecture review
- Wants to know where to refactor first or why delivery is slowing
- Reviews a pull request for design problems
- Suspects a distributed monolith, big ball of mud or god class

Module graph metrics: [modular-monolith-designer](../modular-monolith-designer/SKILL.md) (`module_coupling.py`). Layer violations:
[clean-architecture-layer-reviewer](../clean-architecture-layer-reviewer/SKILL.md) (`layer_rules.py`). Pattern choice: [design-pattern-selector](../design-pattern-selector/SKILL.md).

## Workflow

```
1. SCOPE     -> repository, module or PR; the pain (bugs, slow changes, outages)
2. HOTSPOTS  -> churn x complexity per file over 6-12 months (references/detection-signals.md)
3. DETECT    -> catalogue by level with evidence (file, metric, example) (references/anti-pattern-catalogue.md)
4. ASSESS    -> harm: bug density, change cost, risk; separate harm from taste
5. PRIORITISE-> hotspot rank x harm x fix cost
6. PLAN      -> refactoring per finding, smallest safe steps, tests first
```

## Severity Guide

| Severity | Meaning |
|----------|---------|
| high | Causes defects or blocks delivery now; in a hotspot |
| medium | Raises change cost in active code; will bite soon |
| low | Cosmetic or in stable code; fix opportunistically |

## Review Codes

| Code | Level | Anti-pattern |
|------|-------|--------------|
| AP001 | code | God class / god function in a hotspot |
| AP002 | code | Shotgun surgery: one change touches many files (change coupling) |
| AP003 | code | Feature envy / anaemic domain with logic in services |
| AP004 | code | Primitive obsession for domain concepts (money as float, IDs as raw strings) |
| AP005 | design | Singleton/service locator hiding dependencies |
| AP006 | design | Inheritance for code reuse, deep hierarchies |
| AP007 | design | Leaky abstraction: callers depend on implementation details |
| AP008 | architecture | Cyclic module dependencies / big ball of mud |
| AP009 | architecture | Distributed monolith: services deploy together, share a database |
| AP010 | architecture | Chatty synchronous call chains across services |

## Output

Ranked findings with evidence and severity, harm assessment, refactoring per finding, and a phased plan (quick wins,
hotspot work, structural changes).

## Additional Resources

| File | Content |
|------|---------|
| [anti-pattern-catalogue.md](references/anti-pattern-catalogue.md) | Code, design and architecture anti-patterns: signals, harm, refactoring, false positives |
| [detection-signals.md](references/detection-signals.md) | Git hotspot and change-coupling commands, size/complexity tools, thresholds, report template, sources |
