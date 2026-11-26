# Celery Operations

## Worker pools

| Pool | Use | Notes |
|------|-----|-------|
| prefork (default) | CPU-bound or mixed work | Concurrency about CPU count; isolation between tasks |
| threads | I/O-bound tasks with thread-safe libraries | Lower memory |
| gevent / eventlet | Very many concurrent I/O tasks | Monkey-patching; avoid with C extensions that block |
| solo | Debugging, one task at a time | |

## Memory

- `worker_max_tasks_per_child=1000` and/or `worker_max_memory_per_child=300000` (KB) recycle processes that leak.
- Don't load huge datasets into a task; stream or chunk.

## Shutdown

- SIGTERM = warm shutdown: workers finish current tasks. Set the platform grace period (Kubernetes
  `terminationGracePeriodSeconds`) above `task_time_limit` or accept redelivery (acks_late makes it safe).
- Avoid SIGKILL during deploys; roll workers gradually.

## Monitoring

- Flower for a live view; Prometheus exporters (celery-exporter) for metrics: tasks received/succeeded/failed/retried
  per task name, runtime histograms, queue lengths (from the broker).
- Alert on failure rate, queue latency (age of oldest message) and workers offline.
- Sentry/OTel integration for task exceptions and traces across enqueue -> execution.

## Testing

```python
@pytest.fixture
def celery_eager(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True       # unit tests only; hides serialisation and routing problems
```
- Unit-test task functions directly (call the function body).
- Integration tests with a real broker (Testcontainers) for retries, routing and acks.
- Django: `django_capture_on_commit_callbacks` to assert tasks are enqueued on commit.

## Common incidents

| Symptom | Cause | Fix |
|---------|-------|-----|
| Tasks run twice | Redis visibility timeout shorter than task + countdown; or retries without idempotency | Raise timeout; make tasks idempotent |
| `DoesNotExist` in tasks right after creation | Enqueued before commit | `transaction.on_commit` |
| Workers stuck, queue growing | `.get()` inside tasks; tasks without time limits | Canvas; time limits |
| One worker busy, others idle | Prefetch with long tasks | `worker_prefetch_multiplier=1`, acks_late |
| Beat runs jobs twice | Two beat processes | Single beat or lock-based scheduler |
| Memory grows until OOM | Leaks in long-lived processes | max tasks/memory per child |
