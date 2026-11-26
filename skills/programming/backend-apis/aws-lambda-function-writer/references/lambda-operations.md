# Lambda Operations

## Concurrency math

```
concurrent executions = requests/s x average duration (s)
e.g. 20,000 req/s x 0.08 s = 1,600 concurrent executions
```
- Default account limit is 1,000 concurrent executions per region (raise via quota request well before launch).
- Scaling rate: each function can add up to 1,000 concurrent executions every 10 seconds; bursts beyond that throttle.
- Reserved concurrency guarantees and caps a function (protect downstream systems; isolate noisy functions).
- Provisioned concurrency keeps environments initialised for latency-critical paths (cost even when idle; autoscale it).

## Memory, CPU, architecture

- CPU scales with memory (a full vCPU around 1,769 MB; up to 6 vCPUs at 10,240 MB). Faster functions can be cheaper.
- Use AWS Lambda Power Tuning to find the memory with the best cost/latency.
- arm64 (Graviton) typically costs ~20% less per GB-second with similar or better performance; check native dependencies.

## Databases and networking

- Relational databases: RDS Proxy (connection pooling, IAM auth) or Aurora Data API; otherwise concurrency x pool size
  connections overwhelm the database (see database-connection-pool-tuner).
- VPC functions use Hyperplane ENIs (no per-invocation cold-start penalty today); NAT gateway or VPC endpoints for AWS
  APIs from private subnets.

## Configuration and secrets

- Parameters and Secrets Lambda Extension or Powertools Parameters with caching (TTL) instead of fetching per invocation.
- Environment variables for non-secret config only (encrypted with KMS, but visible to anyone with read access to config).

## Packaging

- Small deployment packages (tree-shake/bundle with esbuild for Node; slim wheels for Python); container images up to
  10 GB when needed.
- Layers for shared dependencies; pin versions.
- Response streaming (Node runtimes, Function URLs) for large or progressive responses (LLM tokens).

## Observability

- Powertools (Python, TypeScript, Java, .NET): structured logging with correlation IDs, embedded metric format metrics,
  X-Ray/OTel tracing, idempotency, batch processing, parameters.
- Alarms: Errors, Throttles, Duration p99 vs timeout, IteratorAge (streams), ApproximateAgeOfOldestMessage (SQS), DLQ
  depth, ConcurrentExecutions vs limits.

## Cost at scale

```
cost ~ invocations x price per request + GB-seconds x price per GB-second (+ provisioned concurrency, data transfer)
```
At sustained very high request rates (hundreds of thousands per second), compare with containers (ECS/Fargate, EKS):
steady high-utilisation workloads are often cheaper on containers; spiky, event-driven work favours Lambda.
