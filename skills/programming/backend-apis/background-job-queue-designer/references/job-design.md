# Job Design

## Backends

| Stack / need | Options |
|--------------|---------|
| Ruby | Sidekiq (Redis), GoodJob / Solid Queue (Postgres) |
| Node | BullMQ (Redis), Graphile Worker (Postgres) |
| Python | Celery (RabbitMQ/Redis), RQ, Dramatiq, arq, Procrastinate (Postgres) |
| Elixir | Oban (Postgres) |
| .NET | Hangfire, MassTransit |
| Go | asynq (Redis), river (Postgres), Machinery |
| Cloud managed | AWS SQS (+ Lambda), Google Cloud Tasks, Azure Service Bus |
| Long-running, multi-step, human waits | Temporal, AWS Step Functions, Azure Durable Functions (workflows, not jobs) |

Postgres-backed queues let you enqueue in the same transaction as your data (no outbox needed) and suit moderate volumes
(thousands of jobs/s with care); Redis/broker-backed queues suit higher throughput.

## Postgres queue with SKIP LOCKED

```sql
-- dequeue a batch without blocking other workers
UPDATE jobs SET state = 'running', locked_at = now(), attempts = attempts + 1
WHERE id IN (SELECT id FROM jobs
             WHERE state = 'queued' AND run_at <= now() AND queue = $1
             ORDER BY priority, run_at
             FOR UPDATE SKIP LOCKED LIMIT $2)
RETURNING *;
-- index: (queue, state, priority, run_at)
```
Reap jobs whose `locked_at` is older than their timeout (worker died) back to `queued`.

## Payload

```json
{"job": "send_invoice_email", "v": 2, "invoiceId": "inv_123", "idempotencyKey": "send_invoice_email:inv_123:issued"}
```
Small, IDs only, versioned so old jobs still in the queue during a deploy are handled.

## Idempotency patterns

| Side effect | Pattern |
|-------------|---------|
| Database update | Conditional update on state (`UPDATE ... WHERE status = 'pending'`); unique constraints |
| Email/SMS/push | Record "sent" with a unique key before/after sending; provider idempotency keys if offered |
| Payment/third-party API | Pass an idempotency key to the provider (Stripe `Idempotency-Key`) derived from the job |
| File generation | Deterministic output path; overwrite is harmless |

## Retries

- Exponential backoff with jitter (e.g. base 10 s, factor 2, cap 1 h, full jitter), 5-25 attempts by job type.
- Classify errors: retryable (timeouts, 5xx, 429 with Retry-After) vs permanent (validation, 404 for deleted entity):
  permanent -> fail fast to dead jobs (or discard if the entity is gone).
- Dead jobs: keep with error and attempts, alert on rate, offer retry from a dashboard.

## Uniqueness

- Unique jobs by key while queued or running (BullMQ `jobId`, Sidekiq Enterprise unique jobs, Oban `unique`,
  a unique index in Postgres queues) to collapse duplicate enqueues ("recalculate stats for tenant 42").
- Debounce/throttle: schedule with a delay and replace pending duplicates.

## Jobs vs workflows

Use a workflow engine when the process has many steps with compensation, waits for hours or days (approvals, timers),
needs durable state per step, or must be visible/queryable as a process. Chaining jobs by hand for this becomes a
distributed state machine nobody can see.
