# Event Sources

## Invocation models

| Model | Sources | Retries | Failure handling |
|-------|---------|---------|------------------|
| Synchronous | API Gateway, ALB, Function URLs, SDK `RequestResponse` | None by Lambda (caller decides) | Return proper status codes |
| Asynchronous | S3, SNS, EventBridge, SDK `Event` | Up to 2 retries (configurable 0-2), max event age up to 6 h | On-failure destination or DLQ |
| Poll-based (event source mapping) | SQS, DynamoDB Streams, Kinesis, Kafka (MSK/self-managed), MQ | Until success/expiry/retention (configurable for streams) | Partial batch responses, DLQ (SQS redrive), on-failure destination for streams |

## SQS

- Batch size and batching window trade latency for efficiency; `ReportBatchItemFailures` for partial failures.
- Visibility timeout >= 6 x function timeout (AWS guidance) so in-flight messages aren't redelivered.
- Redrive policy `maxReceiveCount` (e.g. 5) to a DLQ; alarm on DLQ depth; redrive after fixes.
- FIFO queues: ordering per message group; one failed message blocks its group until it succeeds or goes to the DLQ.
- Maximum concurrency on the event source mapping caps how many functions the queue drives (protects downstream).

## DynamoDB Streams / Kinesis

- Ordered per shard; a failing record blocks the shard. Use `BisectBatchOnFunctionError`, `MaximumRetryAttempts`,
  `MaximumRecordAgeInSeconds`, an on-failure destination, and partial batch responses with checkpointing.
- Parallelization factor (up to 10 per shard) increases throughput while keeping per-key ordering.

## EventBridge / SNS / S3

- At-least-once delivery: idempotent handlers required.
- S3 events can be duplicated or delayed; for strict processing, record processed object versions.
- EventBridge rules with input transformers; DLQs on the rule target for delivery failures.

## API Gateway / ALB / Function URLs

- API Gateway REST/HTTP API integration timeout: 29 s by default (REST APIs can request higher limits for regional APIs);
  function timeouts beyond that waste money.
- Payload limits: 6 MB synchronous request/response (response streaming for larger or progressive responses via Function
  URLs).
- Return errors with proper status codes; unhandled exceptions become 502s.

## Payload and size limits

- Async invocation payload: 256 KB (1 MB for some sources since 2025 updates; check current limits); SQS message 256 KB
  (larger via S3 claim check pattern).
- Store large payloads in S3 and pass references.
