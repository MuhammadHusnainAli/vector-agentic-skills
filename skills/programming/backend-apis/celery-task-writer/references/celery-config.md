# Celery Configuration

## Reliability settings

```python
app.conf.update(
    task_acks_late=True,                    # ack after the task finishes (tasks must be idempotent)
    task_reject_on_worker_lost=True,        # requeue if the worker process dies mid-task
    worker_prefetch_multiplier=1,           # long tasks: don't hoard messages on one worker
    task_time_limit=300, task_soft_time_limit=270,
    task_serializer="json", accept_content=["json"], result_serializer="json",   # never pickle from untrusted brokers
    task_ignore_result=True,                # enable results only for tasks whose results are read
    broker_connection_retry_on_startup=True,
    task_default_queue="default",
)
```

## Brokers

| Broker | Notes |
|--------|-------|
| RabbitMQ | Recommended for reliability; quorum queues (`x-queue-type: quorum`); consumer timeout must exceed the longest task with acks_late |
| Redis | Simple and fast; with acks_late, unacked tasks are redelivered after `visibility_timeout` (default 1 h): set it above the longest task + countdown, or tasks run twice |
| SQS | Managed; visibility timeout same caveat; no chords without a result backend |

## Results

Most tasks don't need results. If you need them (chords, polling status), use Redis or a database backend with
`result_expires`. Store large outputs in object storage and return a reference.

## Routing

```python
app.conf.task_routes = {
    "billing.tasks.*": {"queue": "billing"},
    "reports.tasks.*": {"queue": "bulk"},
    "auth.tasks.send_reset_email": {"queue": "critical"},
}
```
Run separate worker deployments per queue (`celery -A proj worker -Q critical -c 8`).

## Rate limits

`@shared_task(rate_limit="10/s")` is per worker process, not global. For global limits to a third-party API use a
shared token bucket (Redis) or a dedicated queue with fixed concurrency.

## Canvas

```python
chain(fetch_data.s(report_id), transform.s(), store.s()).apply_async()
chord(group(resize.s(img_id, size) for size in SIZES), notify_done.s(img_id)).apply_async()
```
- Chords need a result backend and add overhead; keep groups bounded (thousands, not millions; batch instead).
- Link errors with `link_error` for compensation or alerts.

## Periodic tasks (beat)

```python
app.conf.beat_schedule = {"nightly-reconcile": {"task": "billing.tasks.reconcile", "schedule": crontab(hour=2, minute=0)}}
```
Run exactly one beat process (or django-celery-beat / RedBeat with locking). Tasks must be idempotent per period.
