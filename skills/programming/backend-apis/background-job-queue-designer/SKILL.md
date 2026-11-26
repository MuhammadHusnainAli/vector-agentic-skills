---
name: background-job-queue-designer
description: "Design background job systems that run reliably at high volume: what belongs in a job (slow, retryable, deferrable work), choosing the backend (Sidekiq, BullMQ, Celery, RQ, Oban, Hangfire, river/asynq, Temporal for long workflows, SQS, Cloud Tasks, Postgres-based queues with SKIP LOCKED), job payload design (IDs not objects, versioned), idempotent handlers, at-least-once semantics, retries with exponential backoff and jitter, timeouts and heartbeats, dead jobs, uniqueness and deduplication, priorities and queue separation, concurrency limits per tenant or resource, rate limiting calls to third parties, scheduled and cron jobs with leader election, enqueueing transactionally with the database, worker autoscaling on queue age, graceful shutdown, observability and capacity math. Reviews job code for non-idempotent handlers, objects in payloads, missing timeouts, unbounded retries, enqueue-before-commit races and one giant queue. Use when adding or reviewing async jobs, workers, schedulers or task queues."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Background Job Queue Designer

Jobs move slow and unreliable work (emails, exports, webhooks, image processing, third-party calls) out of the request
path. They also bring distributed-systems problems back in. Every job will eventually run twice. Some will run after the
data they reference changed or was deleted. A job enqueued before its transaction commits will look for a row that
doesn't exist yet. One noisy tenant can fill the queue for everyone. This skill designs job systems that handle all of
that, whatever the framework.

## Trigger Conditions

Activate this skill when the user:
- Moves work to background jobs or adds workers, schedulers or cron
- Chooses a job framework or queue backend
- Has duplicate side effects, stuck or lost jobs, retry storms or a growing backlog
- Needs per-tenant fairness, rate limits to third parties or long-running workflows

Celery specifics: [celery-task-writer](../celery-task-writer/SKILL.md). Broker topology: [rabbitmq-queue-topology-designer](../rabbitmq-queue-topology-designer/SKILL.md). Enqueue from DB transactions:
[outbox-pattern-implementer](../outbox-pattern-implementer/SKILL.md). Retry math: [retry-backoff-policy-designer](../retry-backoff-policy-designer/SKILL.md).

## Workflow

```
1. CLASSIFY  -> per job: latency need, duration, criticality, side effects, external rate limits (references/job-design.md)
2. BACKEND   -> framework/backend from the stack and needs (table in references/job-design.md)
3. PAYLOAD   -> IDs and a version, small; load fresh data in the handler
4. HANDLER   -> idempotent (idempotency key / state checks), timeouts, heartbeats for long work
5. FAILURE   -> retries with backoff + jitter, max attempts, dead-job queue with alerting
6. QUEUES    -> separate by priority and resource (critical, default, bulk, per-third-party); concurrency caps
7. ENQUEUE   -> after commit or via outbox; uniqueness keys for dedupe
8. OPERATE   -> autoscale on queue age, graceful shutdown, dashboards (references/operations-and-capacity.md)
```

## Rules

| Rule | Why |
|------|-----|
| Handlers are idempotent | At-least-once delivery means every job can run twice |
| Payloads carry IDs, not serialised objects | Objects go stale and break on deploys |
| Enqueue after the transaction commits (or use an outbox) | Workers otherwise read rows that don't exist yet, or jobs exist for rolled-back work |
| Every job has a timeout; long jobs heartbeat or checkpoint | Hung workers block capacity forever |
| Retries are bounded, with exponential backoff and jitter | Prevents retry storms against failing dependencies |
| Separate queues for critical vs bulk work | A bulk import must not delay password-reset emails |
| Concurrency limits per tenant and per external API | Fairness and third-party rate limits |
| Scale on queue latency (age of oldest job), not depth | Depth means different things for different jobs |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| JQ001 | high | Handler with side effects isn't idempotent (double charges, double emails) |
| JQ002 | high | Job enqueued inside a transaction before commit |
| JQ003 | high | No timeout; or infinite retries |
| JQ004 | medium | Whole objects or secrets in payloads |
| JQ005 | medium | One queue for everything; no priorities or isolation |
| JQ006 | medium | No dead-job handling or alerting |
| JQ007 | medium | Cron/scheduled jobs that run on every instance (no leader or lock) |
| JQ008 | low | No metrics for queue latency, failure rate and duration per job type |

## Output

Job catalogue (name, queue, payload, idempotency, timeout, retries), framework configuration, handler skeletons,
queue/concurrency layout, scheduling, scaling and dashboards, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [job-design.md](references/job-design.md) | Backends compared, payloads, idempotency, retries, uniqueness, Postgres SKIP LOCKED queues, workflows vs jobs |
| [operations-and-capacity.md](references/operations-and-capacity.md) | Queue layout, fairness, rate limits, scheduling, autoscaling, shutdown, capacity math, metrics |
