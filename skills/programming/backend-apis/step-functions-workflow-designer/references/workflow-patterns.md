# Workflow Patterns

## Saga with compensation

```
ReserveInventory --Catch--> Fail(OrderFailed)
   |
ChargePayment ---Catch--> ReleaseInventory --> Fail(PaymentFailed)
   |
CreateShipment --Catch--> RefundPayment --> ReleaseInventory --> Fail(ShipmentFailed)
   |
Succeed
```
- Each forward step has a compensating step; Catch routes to the compensation chain starting from the last completed step.
- Compensations must be idempotent and retried aggressively (they must eventually succeed); alert if they fail.
- Pass idempotency keys (execution name + step) to every external call.

## Retries per integration

```json
"Retry": [
  {"ErrorEquals": ["Lambda.ServiceException", "Lambda.AWSLambdaException", "Lambda.SdkClientException", "Lambda.TooManyRequestsException"],
   "IntervalSeconds": 1, "MaxAttempts": 6, "BackoffRate": 2, "MaxDelaySeconds": 30, "JitterStrategy": "FULL"},
  {"ErrorEquals": ["States.Timeout"], "MaxAttempts": 2, "IntervalSeconds": 5, "BackoffRate": 2}
]
```
Don't retry business errors (validation failures): throw named errors (`OrderInvalid`) and Catch them separately.

## Callbacks (human approval, external systems)

```json
"WaitForApproval": {
  "Type": "Task",
  "Resource": "arn:aws:states:::sqs:sendMessage.waitForTaskToken",
  "Parameters": {"QueueUrl": "...", "MessageBody": {"token.$": "$$.Task.Token", "orderId.$": "$.orderId"}},
  "TimeoutSeconds": 259200,
  "HeartbeatSeconds": 3600,
  "Catch": [{"ErrorEquals": ["States.Timeout"], "Next": "Escalate"}],
  "Next": "Approved"
}
```
External systems call `SendTaskSuccess`/`SendTaskFailure`/`SendTaskHeartbeat` with the token.

## Large fan-out: Distributed Map

```json
"ProcessFiles": {
  "Type": "Map",
  "ItemReader": {"Resource": "arn:aws:states:::s3:listObjectsV2", "Parameters": {"Bucket": "in", "Prefix": "2026/"}},
  "ItemBatcher": {"MaxItemsPerBatch": 100},
  "MaxConcurrency": 500,
  "ToleratedFailurePercentage": 1,
  "ResultWriter": {"Resource": "arn:aws:states:::s3:putObject", "Parameters": {"Bucket": "out", "Prefix": "results/"}},
  "ItemProcessor": {"ProcessorConfig": {"Mode": "DISTRIBUTED", "ExecutionType": "EXPRESS"}, "StartAt": "Process", "States": {"...": {}}},
  "End": true
}
```
- Inline Map: up to 40 concurrent iterations, results in state payload (256 KB limit).
- Distributed Map: up to 10,000 parallel child executions, items from S3/JSON/CSV, results written to S3.
- Set MaxConcurrency from the downstream capacity (database connections, API rate limits), not the maximum allowed.

## Polling a job

Prefer `.sync` integrations (Glue, ECS RunTask, Batch, Athena, CodeBuild, nested Step Functions) which wait for
completion. Otherwise: Task (start) -> Wait (30 s) -> Task (check) -> Choice (done?) loop with a max-iterations counter.

## Data flow

- JSONata query language (`"QueryLanguage": "JSONata"`) and Variables (`Assign`) reduce Pass states and ResultSelector
  gymnastics.
- Payload limit 256 KB per state input/output: store large data in S3 and pass references.
- Keep only what later states need (`Output`/`ResultSelector`); history size affects cost and debugging.
