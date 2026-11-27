---
name: scalability-bottleneck-analyzer
description: "Find what limits a system's throughput and latency, and what to fix first, using measurements and queueing theory instead of guesses: the USE method (utilisation, saturation, errors) per resource, the RED method per service, Little's law, Amdahl's and Gunther's Universal Scalability Law for why adding servers stops helping, locating the bottleneck along a request path (app threads, connection pools, database CPU and locks, caches, downstream APIs, queues), load testing to find the knee, and fixes ranked by leverage (remove work, cache, batch, parallelise, partition, scale out). Ships queue_model.py, which models each stage of a request path as a G/G/c queue (Erlang C with the Allen-Cunneen correction) and reports utilisation, waiting time, the bottleneck, maximum throughput, throughput at a latency target and a load sweep. Reviews analyses for scaling the wrong tier, averages hiding tails and coordinated omission. Use when a system is slow under load or before scaling it."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Scalability Bottleneck Analyzer

Every system has one resource that saturates first, and until it's fixed, scaling anything else is wasted money. Adding
app servers in front of a database at 95% CPU makes latency worse. Latency doesn't grow linearly with load either: a
stage at 50% utilisation barely queues, while at 90% the same stage can triple response time. This skill locates the
bottleneck with USE/RED measurements, models the path with `scripts/queue_model.py` to see where it saturates and how much
headroom is left, and ranks fixes by leverage.

## Trigger Conditions

Activate this skill when the user:
- Has latency that climbs or errors that appear under load
- Plans to scale and wants to know what will break first
- Interprets load test results or production metrics for capacity
- Asks why adding servers didn't help

Capacity estimates from scratch: [capacity-estimation-calculator](../capacity-estimation-calculator/SKILL.md) (`estimate.py`). Connection pools:
[database-connection-pool-tuner](../../backend-apis/database-connection-pool-tuner/SKILL.md). Caching: [redis-cache-strategy-designer](../../backend-apis/redis-cache-strategy-designer/SKILL.md).

## Laws to Reason With

| Law | Statement | Use |
|-----|-----------|-----|
| Little's law | L = lambda x W (in-flight = rate x time) | Threads/connections needed; check measurements are consistent |
| Utilisation | rho = lambda x S / c | Above ~80%, queueing delay dominates |
| Amdahl | Speedup <= 1 / (serial + parallel/N) | Serial parts cap scaling |
| Universal Scalability Law | C(N) = N / (1 + a(N-1) + bN(N-1)) | Contention (a) and coherency (b) make throughput fall after a peak |

## Workflow

```
1. SYMPTOM   -> which latency/throughput target is missed, at what load (RED per service)
2. PATH      -> stages per request with calls per request (traces) (references/finding-bottlenecks.md)
3. USE       -> utilisation/saturation/errors per resource: CPU, pools, DB, locks, disks, network, downstream quotas
4. MODEL     -> python scripts/queue_model.py --rate R --stage name:ms:servers[:visits] ... --target-ms T
5. VERIFY    -> load test to the knee; compare with the model; watch coordinated omission
6. FIX       -> by leverage: remove work > cache > batch > async > parallelise > partition > scale (references/fixes-by-leverage.md)
7. REPEAT    -> the bottleneck moves; re-measure after each fix
```

## Script Findings (queue_model.py)

| Code | Severity | Meaning |
|------|----------|---------|
| QM001 | error | Stage saturated (utilisation >= 1), with servers needed |
| QM002 | warning | Stage above the utilisation ceiling (default 80%) |
| QM003 | warning | End-to-end percentile misses the latency target |
| QM004 | info | Bottleneck, maximum throughput, headroom and throughput at target |

## Scripts

```bash
python scripts/queue_model.py --rate 800 --stage api:20:32 --stage db:4:8:3 --stage cache:0.5:4:2 --target-ms 100
python scripts/queue_model.py --rate 50 --stage worker:150:10 --cv-service 2 --percentile 99.9 --json
```
SERVICE_MS is time a server is busy per call (not including queueing); SERVERS is concurrent capacity (threads, pool
connections, instances x workers, DB cores); VISITS is calls per request. Exit codes: 0 healthy, 1 errors or warnings,
2 bad arguments.

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SB001 | high | Scaling a tier that isn't the bottleneck |
| SB002 | high | Load tests with coordinated omission (closed-loop tools hiding queueing) |
| SB003 | medium | Decisions from averages; no p95/p99 |
| SB004 | medium | Load tests with unrealistic data volume, cache warmth or think time |
| SB005 | medium | Running stages above 80-85% utilisation in steady state |

## Output

Bottleneck identification with evidence, queueing model results and headroom, load test plan, and fixes ranked by
leverage with expected effect.

## Additional Resources

| File | Content |
|------|---------|
| [finding-bottlenecks.md](references/finding-bottlenecks.md) | USE/RED checklists per resource, tracing the path, load testing and coordinated omission, USL fitting |
| [fixes-by-leverage.md](references/fixes-by-leverage.md) | Fix catalogue per bottleneck type with expected impact, model interpretation, sources |
