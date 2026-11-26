# Finding Bottlenecks

## USE checklist (per resource)

| Resource | Utilisation | Saturation | Errors |
|----------|-------------|------------|--------|
| CPU | % busy per core | Run queue length, throttling (cgroups) | |
| Memory | Used vs limit | Swapping, GC time, OOM kills | OOM |
| Thread/worker pool | Busy workers / max | Queued requests | Rejections |
| DB connection pool | Active / max | Wait time for a connection | Timeouts |
| Database | CPU, IOPS | Lock waits, replication lag, queue depth | Deadlocks, errors |
| Disk | % busy, IOPS, throughput | Queue length, await | |
| Network | Bandwidth vs limit | Retransmits, drops | Connection errors |
| Downstream API | Calls vs quota | 429s, queueing in client | 5xx |
| Queues | Consumer busy % | Lag, age of oldest message | DLQ |

RED per service: Rate, Errors, Duration (p50/p95/p99).

## Tracing the path

Distributed traces show time per span and calls per request (N+1 patterns appear as many identical child spans).
Little's law cross-check: `in-flight requests = throughput x latency`; if pool size is below that, the pool is the limit.

## Load testing

- Open-model load (constant arrival rate: k6 `constant-arrival-rate`, Gatling `constantUsersPerSec`, wrk2) shows queueing;
  closed-model tools that wait for responses before sending more hide it (coordinated omission).
- Production-like data volumes, cache states, payload mixes and think times.
- Ramp in steps, hold each step long enough to stabilise; find the knee where p99 rises sharply.
- Record utilisation of every resource during the test (USE) to see which saturates first.

## Universal Scalability Law

Measure throughput at N = 1, 2, 4, 8, 16 nodes/threads; fit `C(N) = N / (1 + a(N - 1) + bN(N - 1))`. Large `a` =
contention (locks, serial sections); large `b` = coherency costs (cross-node coordination); peak at N* = sqrt((1 - a)/b).
