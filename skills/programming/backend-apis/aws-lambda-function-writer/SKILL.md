---
name: aws-lambda-function-writer
description: "Write AWS Lambda functions that are correct under retries and fast at high concurrency: handler structure with initialisation outside the handler, runtime and architecture choice (arm64/Graviton), memory as the CPU dial, timeouts aligned with callers and queues, event source semantics (API Gateway/Function URLs, ALB, SQS with partial batch failures, SNS, EventBridge, S3, DynamoDB Streams and Kinesis with bisect and checkpointing), retries, destinations and dead-letter queues, idempotency with Powertools, structured logging, metrics and tracing, secrets and configuration, VPC networking and RDS Proxy, concurrency math (reserved, provisioned, account limits, scaling rate), packaging, layers and response streaming. Reviews functions for per-invocation init, non-idempotent handlers on retried sources, whole-batch failures, timeouts above queue visibility, unbounded concurrency against databases and plaintext secrets. Use when writing, reviewing or scaling Lambda functions."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# AWS Lambda Function Writer

Lambda removes servers. It keeps distributed systems. Every asynchronous event source retries, so handlers run more than
once. An SQS batch with one bad message fails all ten unless you report partial failures. A function that scales to 3,000
concurrent executions opens 3,000 database connections. A timeout longer than the queue's visibility timeout delivers the
same message twice while the first copy is still running. This skill writes handlers with those semantics built in, and
sizes concurrency deliberately.

## Trigger Conditions

Activate this skill when the user:
- Writes or reviews a Lambda function in Python, Node.js, Java, Go, .NET or Rust
- Connects Lambda to SQS, SNS, EventBridge, S3, DynamoDB Streams, Kinesis, API Gateway or ALB
- Has duplicate processing, poison messages, throttling, timeouts or database connection exhaustion
- Plans Lambda concurrency and cost at high request rates

Cold starts: [serverless-cold-start-optimizer](../serverless-cold-start-optimizer/SKILL.md). Deployment config: [serverless-framework-config-writer](../serverless-framework-config-writer/SKILL.md). Workflows:
[step-functions-workflow-designer](../step-functions-workflow-designer/SKILL.md). Idempotency in depth: [idempotency-key-designer](../idempotency-key-designer/SKILL.md).

## Workflow

```
1. SOURCE    -> event source semantics: sync vs async vs poll-based; retry behaviour (references/event-sources.md)
2. HANDLER   -> init outside (clients, config), thin handler, typed event parsing, idempotent processing
3. FAILURES  -> partial batch responses, destinations/DLQ, bisect on error for streams, max retry age
4. LIMITS    -> timeout < API/visibility limits; memory from profiling (Power Tuning); arm64
5. CONCURRENCY -> concurrency = rps x duration; reserved caps to protect downstream; provisioned for latency (references/lambda-operations.md)
6. DATA      -> RDS Proxy or Data API for SQL; DynamoDB; secrets via Parameters/Secrets extension with caching
7. OBSERVE   -> Powertools logger/metrics/tracer, structured logs with request IDs, alarms on errors/throttles/age
```

## Handler Template (Python, Powertools)

```python
from aws_lambda_powertools import Logger, Metrics, Tracer
from aws_lambda_powertools.utilities.batch import BatchProcessor, EventType, process_partial_response
from aws_lambda_powertools.utilities.idempotency import DynamoDBPersistenceLayer, idempotent_function, IdempotencyConfig

logger, metrics, tracer = Logger(), Metrics(), Tracer()
processor = BatchProcessor(event_type=EventType.SQS)
persistence = DynamoDBPersistenceLayer(table_name="idempotency")
db = make_db_client()                                            # init once per execution environment

@idempotent_function(data_keyword_argument="order", persistence_store=persistence,
                     config=IdempotencyConfig(event_key_jmespath="orderId"))
def handle_order(order: dict) -> None:
    db.apply(order)

def record_handler(record):
    handle_order(order=record.json_body)

@logger.inject_lambda_context
@tracer.capture_lambda_handler
@metrics.log_metrics
def handler(event, context):
    return process_partial_response(event=event, record_handler=record_handler, processor=processor, context=context)
```
Enable `ReportBatchItemFailures` on the event source mapping so only failed records are retried.

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| LM001 | high | Non-idempotent handler on a retried source (async invoke, SQS, streams, EventBridge) |
| LM002 | high | SQS/stream batch fails as a whole (no partial batch response); poison messages loop |
| LM003 | high | Function timeout >= SQS visibility timeout (set visibility >= 6x timeout) |
| LM004 | high | Unbounded concurrency against a database or API without RDS Proxy/reserved concurrency |
| LM005 | medium | Clients/config created inside the handler on every invocation |
| LM006 | medium | Secrets in plain environment variables instead of Secrets Manager/Parameter Store |
| LM007 | medium | No DLQ/on-failure destination for async invocations |
| LM008 | low | x86 by default where arm64 works; memory never tuned |

## Output

Handler code for the runtime, event source configuration, failure handling, concurrency and memory settings,
IAM least-privilege policy outline, observability setup, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [event-sources.md](references/event-sources.md) | Invocation models, retries and failure handling per source, batching, ordering, payload limits |
| [lambda-operations.md](references/lambda-operations.md) | Concurrency math and limits, memory/arm64, VPC and RDS Proxy, secrets, packaging, streaming, observability, cost |
