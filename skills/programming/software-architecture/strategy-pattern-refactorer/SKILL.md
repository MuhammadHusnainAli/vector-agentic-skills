---
name: strategy-pattern-refactorer
description: "Refactor growing conditionals into the Strategy pattern, or into something lighter, safely and in small steps: recognising when a switch on type, tier, country or provider has become a variation point, characterisation tests first, extracting each branch into a strategy (class, function or map entry), choosing strategies at runtime (registry, configuration, DI, feature flags), handling strategy-specific parameters, default and fallback strategies, composing strategies, and keeping selection logic in one place. Includes worked refactorings in Python, TypeScript, Java and Go, and criteria for stopping at polymorphism, a lookup table or sealed types instead. Reviews code for duplicated switches on the same discriminator, strategies that need the caller's internals, selection logic scattered across callers, and one-strategy abstractions. Use when conditionals keep growing or behaviour must vary by type, customer, region or provider."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Strategy Pattern Refactorer

The signal for Strategy is not "there's an if-statement". It's the same discriminator (customer tier, country, payment
provider, file format) driving branches in several places, with new values arriving every quarter. Each new value means
editing every switch and hoping you found them all. Strategy gathers each variant's behaviour in one place and makes
adding a variant a matter of adding code, not editing it. This skill refactors there step by step under tests, and stops
at a lighter structure (a map of functions, a sealed type) when that's enough.

## Trigger Conditions

Activate this skill when the user:
- Has long if/else or switch blocks on a type, tier, region, provider or format
- Adds a new variant and must change many files
- Asks how to make behaviour pluggable or configurable at runtime

Choosing among patterns: [design-pattern-selector](../design-pattern-selector/SKILL.md). Wiring strategies with a container: [dependency-injection-refactorer](../dependency-injection-refactorer/SKILL.md).

## Decision

| Situation | Use |
|-----------|-----|
| 2-3 stable branches in one place | Leave the conditional |
| Branches are pure calculations, no state | Map/dict of functions |
| Closed set of variants, compiler should check every place | Sealed type / enum with exhaustive match |
| Open set (plugins, providers, per-customer config), variants with dependencies and several operations | Strategy interface + registry |
| Behaviour depends on an object's changing status | State pattern instead |

## Workflow

```
1. FIND      -> every switch on the discriminator (grep), list operations per variant (references/refactoring-steps.md)
2. PIN       -> characterisation tests per variant, including the default branch
3. INTERFACE -> one interface covering the operations that vary together (not one per switch)
4. EXTRACT   -> move one branch at a time into a strategy; switch delegates; tests green each step
5. SELECT    -> registry/factory/DI decides the strategy in one place; unknown values fail loudly or fall back explicitly
6. CLEAN     -> delete the switches; add a test that every known variant is registered
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SR001 | medium | The same discriminator switched on in several places |
| SR002 | medium | Selection logic duplicated across callers |
| SR003 | medium | Strategies reaching into the caller's internals (needs a context object or different split) |
| SR004 | low | Strategy interface with one implementation and no expected variation |
| SR005 | low | Unknown variant silently falls into a default |

## Output

Inventory of conditionals, chosen structure with rationale, step-by-step refactoring with tests, final code in the
user's language, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [refactoring-steps.md](references/refactoring-steps.md) | Worked refactoring from a switch to strategies with tests, in Python and TypeScript |
| [selection-and-variants.md](references/selection-and-variants.md) | Registries, DI-based selection, config and flags, parameters, composition, Java and Go examples, sources |
