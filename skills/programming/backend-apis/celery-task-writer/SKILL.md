---
name: celery-task-writer
description: "Write Celery tasks and configuration that are reliable in production: idempotent tasks that take IDs, acks_late with prefetch multiplier 1 for long tasks, autoretry_for specific exceptions with retry_backoff and jitter, bounded max_retries, soft and hard time limits, enqueueing with transaction.on_commit in Django and SQLAlchemy apps, canvas (chain, group, chord) instead of waiting on results inside tasks, task routing to dedicated queues, rate limits, Celery beat with a single scheduler, result backend choices (or none), broker settings for RabbitMQ and Redis (visibility timeout), worker pools (prefork, threads, gevent), memory limits per child, graceful shutdown, monitoring with Flower and metrics, and testing. Ships celery_lint.py, which analyses task modules with the Python AST and reports enqueue-before-commit, result.get() in tasks, unsafe retries, missing time limits and objects as arguments. Use when writing, reviewing or debugging Celery tasks and workers."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Celery Task Writer

Celery makes background work in Python a decorator away, and its defaults make reliability your job. Tasks are acked
before they run, so a crash loses them. Retries fire immediately unless you add backoff. A task enqueued inside
`transaction.atomic()` can run before the commit and find nothing. A `.get()` inside a task can deadlock the whole pool.
This skill writes tasks and config that avoid these and lints existing code with `scripts/celery_lint.py`.

## Trigger Conditions

Activate this skill when the user:
- Writes or reviews Celery tasks, canvas workflows or Celery configuration
- Has lost, duplicated, stuck or slow tasks, or workers running out of memory
- Sets up retries, rate limits, routing or beat schedules
- Uses Celery with Django, Flask or FastAPI

General job design: [background-job-queue-designer](../background-job-queue-designer/SKILL.md). Broker topology: [rabbitmq-queue-topology-designer](../rabbitmq-queue-topology-designer/SKILL.md). Retry math:
[retry-backoff-policy-designer](../retry-backoff-policy-designer/SKILL.md).

## Task Template

```python
@shared_task(
    bind=True, acks_late=True,
    autoretry_for=(ConnectionError, TimeoutError, TransientAPIError), retry_backoff=True, retry_backoff_max=600,
    retry_jitter=True, max_retries=8,
    soft_time_limit=30, time_limit=60,
)
def send_receipt(self, order_id: int) -> None:
    order = Order.objects.get(id=order_id)          # load fresh state
    if order.receipt_sent_at:                       # idempotent: safe to run twice
        return
    mailer.send_receipt(order, idempotency_key=f"receipt:{order_id}")
    Order.objects.filter(id=order_id, receipt_sent_at__isnull=True).update(receipt_sent_at=now())

# enqueue only after the data is committed
with transaction.atomic():
    order.mark_paid()
    transaction.on_commit(lambda: send_receipt.delay(order.id))
```

## Workflow

```
1. TASK      -> IDs in, idempotent body, specific retryable exceptions, limits (template above)
2. ENQUEUE   -> on_commit; routing to the right queue; countdown/eta for delays
3. COMPOSE   -> chain/group/chord for multi-step work; never .get() inside a task
4. CONFIG    -> acks_late, prefetch, time limits, visibility timeout, serializer json (references/celery-config.md)
5. WORKERS   -> queues per workload, pool type, concurrency, max-tasks/memory per child
6. LINT      -> python scripts/celery_lint.py app/ (fix high and medium)
7. OPERATE   -> monitoring, beat singleton, graceful shutdown, tests (references/celery-operations.md)
```

## Lint Codes (celery_lint.py)

| Code | Severity | Problem |
|------|----------|---------|
| CL001 | high | Enqueue inside a transaction without on_commit |
| CL002 | high | `.get()` on another task inside a task |
| CL003 | high | `max_retries=None` |
| CL004 | medium | Retries without backoff |
| CL005 | medium | `autoretry_for=(Exception,)` |
| CL006 | medium | No time limits on the task |
| CL007 | medium | Object (model) passed as a task argument |
| CL008 | medium | `time.sleep()` in a task |
| CL009 | info | `acks_late` not set |

## Scripts

```bash
python scripts/celery_lint.py app/tasks.py app/services/ [--json]
```
Static analysis with `ast`: decorators `@shared_task`, `@app.task`, `@celery.task`; enqueue calls `.delay` and
`.apply_async`; Django `transaction.atomic` blocks and decorators. Global settings (e.g. `task_acks_late`,
`task_time_limit`) aren't read: treat CL006/CL009 as satisfied if set globally.
Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable input or syntax error.

## Output

Task code, Celery configuration, routing and worker layout, beat schedule, monitoring, tests and lint results.

## Additional Resources

| File | Content |
|------|---------|
| [celery-config.md](references/celery-config.md) | Settings for reliability, brokers (RabbitMQ, Redis visibility timeout), serializers, results, routing, canvas |
| [celery-operations.md](references/celery-operations.md) | Worker pools and concurrency, memory, beat, shutdown, monitoring, testing, common incidents |
