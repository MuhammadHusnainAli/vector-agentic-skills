---
name: technical-spike-planner
description: "Plan and run technical spikes that buy down uncertainty fast and end in a decision: recognising when a spike is needed (unestimable stories, unknown technology, performance or integration risk, architectural choices), framing a falsifiable question with success criteria and a decision it informs, time-boxing (usually 1-5 days), choosing the spike type, designing the smallest experiment that answers the question, measuring honestly, writing the spike report (question, approach, findings with numbers, recommendation, follow-up stories, what was not tested), and disposing of spike code. Includes a spike card template, report template and examples. Reviews spikes for missing questions or time boxes, criteria set after results and spike code shipped to production. Use when planning, running or reviewing a technical spike or proof of concept."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Technical Spike Planner

A spike is a time-boxed experiment to answer a question the team can't answer by thinking: can this library handle our
load, does the vendor's API support our flow, how long would the migration take. Good spikes have one sharp question,
success criteria written before anyone codes, a strict time box and a written answer that changes the backlog. Bad
spikes are two weeks of "exploring X" that end with a demo, no numbers, and prototype code that quietly becomes
production. This skill frames spikes, designs the minimal experiment, and writes the report that feeds the decision.

## Trigger Conditions

Activate this skill when the user:
- Can't estimate a story because of technical unknowns
- Evaluates a technology, vendor, architecture option or performance risk
- Wants a proof of concept or prototype, or reviews spike results

Decision recording: [architecture-decision-record-writer](../architecture-decision-record-writer/SKILL.md). Comparing options after spikes:
[architecture-tradeoff-analyzer](../architecture-tradeoff-analyzer/SKILL.md). Load characteristics: [scalability-bottleneck-analyzer](../scalability-bottleneck-analyzer/SKILL.md).

## Spike Card

```
Question:   Can PostgreSQL full-text search return results for our 2M-product catalogue at p95 < 150 ms under 200 req/s?
Decision:   Use Postgres FTS (no new infrastructure) vs introduce OpenSearch
Success:    p95 < 150 ms, relevance acceptable on 50 reference queries (>= 40 judged good by PM)
Time box:   3 days, 1 engineer
Out of scope: synonyms, multilingual, production hardening
Output:     report + recommendation + follow-up stories; code thrown away (benchmark scripts kept)
```

## Spike Types

| Type | Answers | Typical experiment |
|------|---------|--------------------|
| Feasibility | Can it be done at all? | Thinnest working path |
| Performance | Is it fast/scalable enough? | Benchmark with realistic data and load |
| Integration | Does it work with X? | Call the real API/sandbox for the hard flow |
| Vendor/library evaluation | Which option fits? | Same scenario against 2-3 candidates |
| Architecture prototype | Does this structure hold? | Skeleton of the risky part |
| UX prototype | Will users understand it? | Clickable prototype with 5 users |

## Workflow

```
1. NEED      -> story unestimable or decision blocked by an unknown (references/spike-design.md)
2. QUESTION  -> one falsifiable question; the decision it informs; success criteria in numbers
3. BOX       -> time box and people; what's out of scope
4. DESIGN    -> smallest experiment answering the question; realistic data where it matters
5. RUN       -> stop at the time box; record measurements and surprises daily
6. REPORT    -> findings, recommendation, confidence, what wasn't tested (references/spike-report.md)
7. ACT       -> ADR/decision, follow-up stories with estimates, code disposed or kept only as scripts
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SP001 | high | No concrete question or decision linked |
| SP002 | high | Success criteria defined after seeing results |
| SP003 | medium | No time box, or time box extended repeatedly |
| SP004 | medium | Unrealistic test conditions (toy data, no load, sandbox-only quirks ignored) |
| SP005 | medium | Spike code promoted to production without rework |
| SP006 | low | Findings not written down or not turned into backlog items/ADRs |

## Output

Spike card, experiment design, report with numbers and recommendation, follow-up stories, and decision record.

## Additional Resources

| File | Content |
|------|---------|
| [spike-design.md](references/spike-design.md) | When to spike, framing questions, experiment design per type, time boxing, avoiding bias, sources |
| [spike-report.md](references/spike-report.md) | Report template, worked example, turning findings into stories and ADRs, disposing of code |
