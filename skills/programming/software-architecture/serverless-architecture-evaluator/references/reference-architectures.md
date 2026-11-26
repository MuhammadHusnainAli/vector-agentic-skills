# Reference Architectures

## Serverless API

API Gateway/Function URL -> functions per bounded context (not per endpoint) -> DynamoDB or Aurora via RDS Proxy;
Cognito/OIDC authoriser; CloudFront in front. Fits variable traffic, small teams.

## Event pipeline

S3/EventBridge/SQS -> functions (batch, partial failures) -> Step Functions for multi-step workflows -> S3/warehouse.
Fits ETL, document processing, webhooks.

## Hybrid core

Container services (ECS/EKS/Cloud Run) for the steady, latency-critical core API with connection pools and caches;
functions for edges: webhooks, file processing, scheduled jobs, fan-out notifications, glue between SaaS systems.
Often the best total cost and operability.

## Scheduled and batch jobs

EventBridge Scheduler -> function (short) or Fargate task / Batch (long). Idempotent, resumable.

## Anti-patterns

| Anti-pattern | Problem | Instead |
|--------------|---------|---------|
| Function per endpoint with shared code copied | Deployment sprawl, cold starts everywhere | Function per bounded context with a router |
| Function calling function synchronously | Double billing, latency, error handling | In-process calls, Step Functions, or events |
| Lambda as a long-polling worker | Paying for idle waiting | Event source mappings or containers |
| Monolithic function doing everything | Large package, slow cold start, broad permissions | Split by context and permission scope |
| Unbounded fan-out into a database | Connection exhaustion, throttling | Reserved concurrency, queues, RDS Proxy |

## Sources

AWS Well-Architected Serverless Applications Lens; Yan Cui, *Production-Ready Serverless* and blog;
CNCF Serverless Whitepaper; Gregor Hohpe, *Cloud Strategy*.
