# Evaluation Model

## Workload profile

| Field | Value |
|-------|-------|
| Requests per month / peak rps / baseline rps | |
| Duration p50 / p99 | |
| Memory per invocation | |
| Payload sizes (in/out) | |
| State held between requests | |
| Downstream systems and their connection limits | |
| Latency SLO (p99) | |
| Data residency / compliance | |

## Cost formulas (fill in current prices for the region)

```
Functions  = requests x price_per_request
           + requests x duration_s x memory_GB x price_per_GB_s
           + provisioned concurrency (if used) + API gateway per-request + data transfer
Containers = instances x hours x price_per_instance_hour (+ load balancer + idle headroom)
instances  = ceil(peak_rps x duration_s / concurrency_per_instance / target_utilisation)   (Little's law)
```

## Worked example (illustrative us-east-1 on-demand prices; verify current pricing)

API with 50 ms average duration at 512 MB (Lambda $0.20 per million requests + $0.0000166667 per GB-s; HTTP API $1.00 per
million for the first 300M then $0.90; Fargate 2 vCPU/4 GB about $72 per month; containers assumed I/O-bound at about
150 rps each at 60% utilisation, minimum 2 for availability):

| Load | Requests/month | Lambda (compute + requests) | HTTP API | Containers |
|------|----------------|-----------------------------|----------|------------|
| 20 rps average | 52M | ~$32 | ~$52 | 2 instances ~ $145 + LB |
| 500 rps average | 1.3B | ~$800 | ~$1,200 | 4 instances ~ $290 + LB |
| 5,000 rps average | 13B | ~$8,000 | ~$11,700 | 34 instances ~ $2,450 + LB |

Compute: 52M x 0.05 s x 0.5 GB = 1.3M GB-s = $22, plus 52 x $0.20 = $10. Containers at 5,000 rps: 5,000 / 150 = 34.
The crossover for request/response APIs usually sits between tens and a few hundred sustained rps; spiky traffic pushes
it higher because containers pay for idle peak capacity, and CPU-bound handlers lower per-instance throughput.

## Limits checklist

- Max execution time (Lambda 15 min, Azure Consumption 10 min, Cloud Run requests up to 60 min)
- Payload limits (6 MB sync / 256 KB async on Lambda), response streaming availability
- Concurrency quotas and scaling rate; burst behaviour
- Cold-start latency for the runtime and package size
- Ephemeral storage, memory and vCPU ceilings, GPU availability
- Connection limits of downstream databases

## Lock-in assessment

| Layer | Lock-in | Mitigation |
|-------|---------|-----------|
| Function code | Low if handlers are thin over portable core logic | Hexagonal structure |
| Event sources/triggers | Medium | Adapter per source |
| Managed services (DynamoDB, Step Functions, EventBridge) | High | Accept deliberately where value is high; abstract only where a move is realistic |

## ADR template

Context (profile, numbers) -> Options (serverless, containers, hybrid) -> Decision -> Consequences (cost at 1x/3x, latency,
ops) -> Revisit triggers (load, cost, SLO, team changes).
