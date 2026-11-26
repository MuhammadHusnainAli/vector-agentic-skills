---
name: azure-functions-trigger-writer
description: "Write Azure Functions with the right triggers and bindings and correct failure semantics: HTTP, Timer, Queue Storage, Service Bus (sessions, dead-lettering, max delivery count), Event Hubs (checkpointing, partitions, batch processing), Event Grid, Blob (Event Grid-based), Cosmos DB change feed and Durable Functions orchestrations; the isolated worker model for .NET and the v4 programming model for Node.js and Python; host.json concurrency and retry settings; idempotency under at-least-once delivery; managed identity connections instead of connection strings; hosting plans (Flex Consumption, Premium, Dedicated, Container Apps) and scale limits; Application Insights logging. Reviews functions for in-process .NET on a retired model, connection strings with keys, non-idempotent queue handlers, Event Hubs batches that fail as a whole, timer triggers running on every instance and long work in HTTP triggers. Use when writing or reviewing Azure Functions."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Azure Functions Trigger Writer

Each Azure Functions trigger has its own delivery contract. Service Bus retries a message until its max delivery count and
then dead-letters it. Event Hubs never redelivers what you checkpointed past, so one exception in a batch can mean silent
loss or endless replays depending on how you handle it. Timer triggers run once per app, not once per instance, but only
with a healthy storage lock. This skill writes functions in the current programming models with those contracts handled,
identity-based connections, and host settings that match the downstream capacity.

## Trigger Conditions

Activate this skill when the user:
- Writes Azure Functions in C#, JavaScript/TypeScript, Python, Java or PowerShell
- Connects functions to Service Bus, Event Hubs, Event Grid, Storage, Cosmos DB or HTTP
- Builds Durable Functions orchestrations
- Has duplicate processing, lost events, poison messages or scaling problems on Azure Functions

Cold starts: [serverless-cold-start-optimizer](../serverless-cold-start-optimizer/SKILL.md). Queue design: [background-job-queue-designer](../background-job-queue-designer/SKILL.md).

## Trigger Semantics

| Trigger | Delivery | On exception | Must have |
|---------|----------|--------------|-----------|
| HTTP | Synchronous | 500 to caller | Fast responses (230 s LB limit); async pattern for long work |
| Timer | Singleton via blob lease | Next schedule | Idempotent run; `RunOnStartup` false in production |
| Queue Storage | At least once | Retry up to `maxDequeueCount` (5) then `-poison` queue | Idempotency |
| Service Bus | At least once (peek-lock) | Abandon -> redelivery up to MaxDeliveryCount then DLQ | Idempotency; sessions for ordering |
| Event Hubs | At least once per checkpoint | Batch checkpointed anyway unless retry policy | Per-event try/catch, own dead-letter store |
| Event Grid | At least once, retries up to 24 h | Retry with backoff, then dead-letter blob if configured | Dead-letter destination |
| Cosmos DB change feed | At least once (lease container) | Retry policy / batch replay | Idempotent upserts |

## Workflow

```
1. MODEL     -> .NET isolated worker; Node v4; Python v2 (decorators) (references/trigger-code.md)
2. TRIGGER   -> pick per semantics above; batch where supported (Service Bus, Event Hubs, Cosmos)
3. FAILURES  -> poison/DLQ handling, retry policies, per-item error handling in batches
4. IDENTITY  -> managed identity connections (`__fullyQualifiedNamespace`), Key Vault references
5. HOST      -> host.json concurrency, prefetch, batch sizes, function timeout (references/hosting-and-host-json.md)
6. PLAN      -> Flex Consumption / Premium / Dedicated / Container Apps by latency, VNet and duration needs
7. OBSERVE   -> Application Insights with sampling, correlation, alerts on DLQ depth and failures
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| AF001 | high | Non-idempotent handlers on at-least-once triggers |
| AF002 | high | Event Hubs batch processing without per-event error handling (loss or replay storms) |
| AF003 | high | Connection strings with account keys in settings instead of managed identity |
| AF004 | medium | .NET in-process model (support ends November 2026); migrate to isolated worker |
| AF005 | medium | Long-running work in HTTP triggers instead of Durable Functions/queues |
| AF006 | medium | No dead-letter handling or alerting for Service Bus/Event Grid/poison queues |
| AF007 | medium | Concurrency settings that overwhelm downstream databases |
| AF008 | low | Non-deterministic code in Durable orchestrators (DateTime.Now, I/O, random) |

## Output

Function code per language and model, bindings and host.json, identity and app settings, failure handling,
hosting plan recommendation, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [trigger-code.md](references/trigger-code.md) | Code for each trigger in C# isolated, TypeScript v4 and Python v2; batches; Durable Functions patterns |
| [hosting-and-host-json.md](references/hosting-and-host-json.md) | host.json settings, retries, identity connections, hosting plans and scale limits, monitoring |
