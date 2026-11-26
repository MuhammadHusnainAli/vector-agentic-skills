# Operations and Cost

## Idempotent starts

Standard workflows reject a second `StartExecution` with the same name (within 90 days of the first) and identical input
returns the existing execution: use a business key as the execution name (`order-123-fulfil`). Express workflows don't
deduplicate: make steps idempotent.

## Versions and aliases

Publish versions and route an alias (`prod`) to them; shift traffic gradually (e.g. 10% to the new version) and roll back
by moving the alias. In-flight Standard executions keep running on the version they started with.

## Cost math

```
Standard: state transitions per execution x executions x price per 1,000 transitions
Express:  requests x price per request + duration (GB-seconds, billed in 100 ms increments at 64 MB blocks)
```
- A 10-state Standard workflow at 1M executions/month = 10M transitions.
- High-volume, short workflows are often an order of magnitude cheaper as Express.
- Pattern: Standard parent for the long business process, Express children (or Distributed Map with Express children)
  for high-volume inner steps.
- Direct service integrations remove Lambda invocation cost and latency.

## Quotas to watch

StartExecution rate, state transitions per second (Standard), open executions, execution history events (25,000 per
Standard execution: use child workflows for long loops), payload size 256 KB, Map concurrency.

## Monitoring

| Metric / signal | Alert on |
|-----------------|----------|
| ExecutionsFailed, ExecutionsTimedOut, ExecutionsAborted | Any increase |
| ExecutionThrottled, service integration throttles | Sustained |
| ExecutionTime p99 | Above SLO |
| Compensation path executions | Any (business attention) |
| Callback tasks pending past expectation | Stuck approvals |

Enable X-Ray tracing and CloudWatch Logs (ERROR level for Standard in production, ALL for Express when debugging).

## Debugging

- Execution event history shows each state's input/output and error; Redrive restarts failed Standard executions from
  the failed state (after fixing the cause).
- TestState API tests a single state with given input, including retries and Catch, without deploying.
- Workflow Studio for visual review; asl_lint.py in CI for structural problems.
