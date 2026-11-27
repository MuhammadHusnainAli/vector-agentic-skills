---
name: sequence-diagram-generator
description: "Turn a flow (from code, traces, an API spec, logs or a verbal description) into sequence diagrams that show what really happens, including the parts that usually get left out: synchronous vs asynchronous messages, return values, alt/opt/loop/par blocks, timeouts and retries, error and compensation paths, transactions and their boundaries, activation bars, notes for invariants, and grouping by system boundary. Produces Mermaid, PlantUML or WebSequenceDiagrams/ZenUML text, chooses the right granularity (system-level vs service-level vs class-level), and splits large flows into readable diagrams. Includes extraction recipes from OpenTelemetry traces and code. Reviews diagrams for happy-path-only flows, missing async semantics, unnamed participants, mixed abstraction levels, and diagrams too large to read. Use when documenting or designing interactions between users, services or components."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Sequence Diagram Generator

A sequence diagram answers "what happens, in what order, when X?" and is the clearest way to review a distributed flow
before it's built or to explain one that already exists. Most sequence diagrams show only the happy path with
synchronous arrows. The questions that matter in production get skipped: what happens when payment times out, which
calls are async, where the transaction ends, what gets retried. This skill derives the flow from real sources, draws it
as text-based diagrams at the right level, and includes the failure paths.

## Trigger Conditions

Activate this skill when the user:
- Wants a sequence diagram of a flow, API interaction, protocol (OAuth, payments) or use case
- Documents an existing flow from code, traces or logs
- Reviews a design's interactions, failure handling or async behaviour

Static structure: [c4-model-diagram-generator](../c4-model-diagram-generator/SKILL.md). Other diagram types: [mermaid-diagram-writer](../mermaid-diagram-writer/SKILL.md). Saga flows:
[saga-pattern-designer](../saga-pattern-designer/SKILL.md).

## Notation (Mermaid)

| Element | Syntax | Meaning |
|---------|--------|---------|
| Sync call | `A->>B: request` | Caller waits |
| Return | `B-->>A: response` | Reply |
| Async message | `A-)B: event` | Fire and forget / message |
| Activation | `activate B` / `+`/`-` suffix | B is busy |
| Alternative | `alt cond ... else ... end` | Branches |
| Optional | `opt cond ... end` | Conditional step |
| Loop | `loop every 5s ... end` | Repetition, retries |
| Parallel | `par ... and ... end` | Concurrent calls |
| Critical/break | `critical ... option ... end`, `break` | Must-complete sections, early exit |
| Note | `Note over A,B: text` | Invariants, transactions |
| Boxes | `box Cloud ... end` | System boundaries |

## Workflow

```
1. SCOPE     -> one scenario, one question; level: system, service or component
2. SOURCE    -> code paths, traces (OpenTelemetry), API specs, logs, or interview (references/extraction-recipes.md)
3. PARTICIPANTS -> named consistently with C4/glossary; ordered left to right by first interaction
4. HAPPY PATH -> messages with sync/async semantics and returns
5. FAILURES  -> alt blocks for errors, timeouts, retries, compensations
6. ANNOTATE  -> transaction boundaries, idempotency keys, latency budgets as notes
7. SPLIT     -> > ~25 messages: split by phase and link diagrams (references/diagram-patterns.md)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SQ001 | high | Only the happy path; no error, timeout or retry handling shown |
| SQ002 | medium | Async messages drawn as synchronous calls (or vice versa) |
| SQ003 | medium | Participants at mixed levels (a service next to a class next to a team) |
| SQ004 | medium | Diagram too large to read (> ~25 messages, > ~8 participants) |
| SQ005 | low | Generic participant names (Service1, Backend) or unlabelled returns |

## Output

Sequence diagram(s) as text in the chosen syntax, a short narrative per diagram, failure scenarios, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [diagram-patterns.md](references/diagram-patterns.md) | Patterns: request/response, async events, saga, OAuth, retries, timeouts; Mermaid and PlantUML examples |
| [extraction-recipes.md](references/extraction-recipes.md) | Deriving diagrams from traces, code, logs and API specs; granularity rules; sources |
