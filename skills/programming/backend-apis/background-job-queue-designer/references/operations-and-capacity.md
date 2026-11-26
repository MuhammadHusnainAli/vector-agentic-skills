# Operations and Capacity

## Queue layout

| Queue | Examples | Workers |
|-------|----------|---------|
| critical | password reset, payment confirmation, 2FA | Always-on, high priority, small and fast jobs |
| default | emails, webhooks, notifications | Autoscaled |
| bulk | imports, exports, reports, backfills | Separate workers; low priority; can be paused |
| integration-<vendor> | calls to one third-party API | Concurrency capped to the vendor's rate limit |

## Fairness

- Per-tenant concurrency limits (BullMQ groups, Sidekiq Enterprise limiter, Oban partitioned limits, or a semaphore in
  Redis) so one tenant's 1M-job import doesn't starve others.
- Or per-tenant sub-queues served round-robin.

## Rate limits to third parties

Token bucket per vendor (and per customer credential), shared across workers (Redis). On 429, respect Retry-After and
reschedule rather than sleeping in the worker.

## Scheduling

- Cron jobs run once per schedule: scheduler with leader election or a lock (`pg_try_advisory_lock`, Redis lock with
  TTL), or the framework's scheduler (Sidekiq-cron, BullMQ repeatable jobs, Oban cron, Celery beat single instance).
- Scheduled jobs enqueue work; they don't do heavy work themselves.
- Make every scheduled job idempotent per period (key by date).

## Autoscaling and capacity

```
workers needed = arrival rate x average duration / target utilisation
e.g. 2,000 jobs/s x 0.15 s / 0.7 = ~430 concurrent workers (threads/processes across pods)
```
- Scale on queue latency (oldest job age) with KEDA or cloud autoscalers; set a ceiling (dependencies have limits too).
- For bursty bulk queues, accept latency instead of scaling the database to match.

## Graceful shutdown

On SIGTERM: stop fetching, finish in-flight jobs up to a grace period (shorter than the platform's kill timeout), then
re-enqueue or release unfinished jobs (most frameworks do this; long jobs need checkpoints).

## Metrics

Per job type: enqueued/s, completed/s, failed/s, retries, dead jobs, duration p50/p99, queue latency (time from enqueue
to start). Alert on queue latency SLO breaches and dead-job rates, not on raw depth.
