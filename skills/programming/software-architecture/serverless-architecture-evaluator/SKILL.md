---
name: serverless-architecture-evaluator
description: "Decide whether serverless (functions, managed queues, event buses, serverless databases) fits a workload, and where it doesn't, using evidence rather than fashion: workload profile (traffic shape, duration, latency SLOs, state, connections), cost crossover against containers at sustained load, cold-start and concurrency limits, vendor lock-in and portability, operational model and team skills, data access patterns (connection-heavy SQL vs DynamoDB), observability and local development, security and compliance, and hybrid designs (serverless edges and glue around container cores). Includes a fit rubric, cost formulas, reference architectures and an ADR template. Reviews proposals for long-running work on functions, function-to-function chains, unpooled relational databases and missing cost estimates. Use when evaluating serverless for a new system or migration."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Serverless Architecture Evaluator

Serverless is a cost and operations model as much as an architecture. You pay per request and per millisecond instead of
per server, scale to zero, and hand patching and capacity to the provider. That's a bargain for spiky, event-driven,
glue-heavy workloads and a tax on steady high-throughput services, long computations and connection-heavy SQL apps. This
skill profiles the workload, estimates cost on both models, checks the hard limits, and recommends serverless, containers
or a hybrid, with the reasoning written down.

## Trigger Conditions

Activate this skill when the user:
- Asks whether to build a system (or part of it) serverless
- Compares Lambda/Functions/Cloud Run with containers or VMs
- Sees serverless costs or latency growing and questions the choice
- Needs an ADR for the hosting model

Implementation: [aws-lambda-function-writer](../../backend-apis/aws-lambda-function-writer/SKILL.md), [serverless-cold-start-optimizer](../../backend-apis/serverless-cold-start-optimizer/SKILL.md). Trade-off method:
[architecture-tradeoff-analyzer](../architecture-tradeoff-analyzer/SKILL.md). Cost comparison over years: [build-vs-buy-evaluator](../build-vs-buy-evaluator/SKILL.md) (`tco_compare.py`).

## Fit Rubric

| Factor | Favours serverless | Favours containers/VMs |
|--------|--------------------|------------------------|
| Traffic shape | Spiky, unpredictable, idle periods | Steady, high baseline utilisation |
| Execution time | Short (ms to minutes) | Long-running, streaming, minutes to hours |
| Latency SLO | Tolerates occasional cold starts, or budget for provisioned capacity | Strict p99 single-digit ms |
| State and connections | Stateless, HTTP/DynamoDB-style data access | Persistent connections, large in-memory caches, relational pools |
| Work type | Event glue, webhooks, ETL steps, scheduled jobs, APIs with variable load | CPU/GPU-heavy, ML serving at scale, high-throughput streaming |
| Team | Small team, little ops capacity | Platform team, existing Kubernetes expertise |
| Portability need | Low | Multi-cloud or on-prem required |

## Workflow

```
1. PROFILE   -> requests/day, peak rps, duration p50/p99, memory, payload, state, connections (references/evaluation-model.md)
2. LIMITS    -> timeouts, payload sizes, concurrency, cold starts, connection limits vs the profile
3. COST      -> monthly cost serverless vs containers at expected and 3x load; find the crossover
4. OPS       -> deploy, observe, debug, test locally; team skills
5. RISKS     -> lock-in, quotas, noisy-neighbour downstream effects, compliance
6. DECIDE    -> serverless, containers or hybrid per component (references/reference-architectures.md)
7. RECORD    -> ADR with numbers and revisit triggers (e.g. "revisit if sustained load > 2k rps")
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SV001 | high | Long-running, CPU-heavy or streaming work forced into functions |
| SV002 | high | Relational DB accessed by unbounded function concurrency without pooling/proxy |
| SV003 | medium | Synchronous chains of functions calling functions (latency and cost stack) |
| SV004 | medium | No cost estimate at expected and peak load; egress and per-request costs ignored |
| SV005 | medium | Latency SLO incompatible with cold starts and no mitigation budgeted |
| SV006 | low | No revisit trigger recorded for when the workload changes |

## Output

Workload profile, limit check, cost comparison with crossover point, ops and risk assessment, recommendation per
component, and an ADR.

## Additional Resources

| File | Content |
|------|---------|
| [evaluation-model.md](references/evaluation-model.md) | Profile template, cost formulas with worked example, limits checklist, lock-in assessment, ADR template |
| [reference-architectures.md](references/reference-architectures.md) | Serverless API, event pipeline, hybrid core, scheduled jobs, anti-patterns, sources |
