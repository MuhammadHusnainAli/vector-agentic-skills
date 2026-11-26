---
name: step-functions-workflow-designer
description: "Design AWS Step Functions workflows that survive failures and scale: Standard vs Express workflows by duration, volume and exactly-once needs, direct service integrations instead of glue Lambdas, Retry with backoff and jitter and Catch with compensation (sagas), callbacks with task tokens and heartbeats, Map and Distributed Map for large fan-out with concurrency limits and failure tolerance, Parallel branches, JSONata and variables for data flow, payload limits and S3 offloading, idempotent executions by name, versions and aliases for safe deploys, cost math per state transition, and observability. Ships asl_lint.py, which checks state machine definitions (including nested branches and Map processors) for broken transitions, unreachable states, missing Next/End, misplaced States.ALL, Tasks without Retry or Catch, callbacks without timeouts, unbounded Map concurrency and Choices without Default. Use when designing, reviewing or debugging Step Functions workflows."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Step Functions Workflow Designer

Step Functions moves retries, waits and branching out of your code and into a state machine, but it only helps if the
definition handles failure. A Task without Retry fails the whole order on one Lambda throttle. A callback without a
timeout can wait a year. A Map without MaxConcurrency sends ten thousand parallel calls into a database. This skill picks
the workflow type, designs states with retries, compensation and bounded fan-out, and checks definitions with
`scripts/asl_lint.py`.

## Trigger Conditions

Activate this skill when the user:
- Designs or reviews a Step Functions state machine (ASL JSON/YAML, CDK, SAM, Serverless)
- Implements sagas, approval flows, batch processing or ETL with Step Functions
- Chooses between Standard and Express workflows, or Step Functions and queues/code
- Debugs failed, stuck or expensive executions

Lambda functions inside the workflow: [aws-lambda-function-writer](../aws-lambda-function-writer/SKILL.md). Deployment: [serverless-framework-config-writer](../serverless-framework-config-writer/SKILL.md).
Idempotency: [idempotency-key-designer](../idempotency-key-designer/SKILL.md).

## Standard vs Express

| | Standard | Express |
|---|----------|---------|
| Max duration | 1 year | 5 minutes |
| Execution semantics | Exactly-once per execution (per state) | At-least-once (async) / at-most-once (sync) |
| Pricing | Per state transition | Per request + duration and memory |
| Start rate | High, with quotas | Very high (100k+/s) |
| History | Full execution history in console/API | CloudWatch Logs |
| Use | Long-running business processes, human steps, sagas | High-volume, short event processing, API orchestration |

## Workflow

```
1. TYPE      -> Standard or Express (table above); nest Express inside Standard for high-volume inner loops
2. STATES    -> direct service integrations (DynamoDB, SQS, SNS, EventBridge, ECS, Glue, Bedrock) over glue Lambdas (references/workflow-patterns.md)
3. FAILURES  -> Retry per error with backoff + jitter; Catch to compensation states; Fail with clear errors
4. WAITS     -> .waitForTaskToken with TimeoutSeconds + HeartbeatSeconds; .sync for jobs
5. FAN-OUT   -> Map MaxConcurrency; Distributed Map with ToleratedFailurePercentage and batching for large datasets
6. DATA      -> JSONata/variables, keep payloads under 256 KB (offload to S3), minimal state output
7. LINT      -> python scripts/asl_lint.py definition.asl.json
8. OPERATE   -> execution names for idempotency, versions/aliases, alarms, cost per execution (references/operations-and-cost.md)
```

## Lint Codes (asl_lint.py)

| Code | Severity | Check |
|------|----------|-------|
| AS001 | error | StartAt missing or not a state |
| AS002 | error | Transition to a state that doesn't exist |
| AS003 | error | Missing Next/End (or both set) |
| AS004 | error | States.ALL not alone and last in Retry/Catch |
| AS005 | warning | Unreachable state |
| AS006 | warning | Task without Retry |
| AS007 | warning | Task without Catch |
| AS008 | warning | Callback/activity Task without TimeoutSeconds or HeartbeatSeconds |
| AS009 | warning | Map without MaxConcurrency |
| AS010 | warning | Choice without Default |
| AS011 | info | Retry without explicit MaxAttempts or with BackoffRate <= 1 |

## Scripts

```bash
python scripts/asl_lint.py statemachine.asl.json [--json]
```
Reads JSON (YAML when PyYAML is installed); lints nested Parallel branches and Map processors. Exit codes: 0 clean (info
allowed), 1 errors or warnings, 2 unreadable input. Run it in CI on synthesised definitions (e.g. from `cdk synth`).

## Output

State machine definition, workflow type decision, error handling and compensation map, fan-out limits, data flow,
deployment and monitoring setup, lint results.

## Additional Resources

| File | Content |
|------|---------|
| [workflow-patterns.md](references/workflow-patterns.md) | Saga with compensation, callbacks, Distributed Map, polling, retries per integration, JSONata, payload offloading |
| [operations-and-cost.md](references/operations-and-cost.md) | Idempotent starts, versions/aliases, quotas, cost math, Standard vs Express nesting, monitoring, debugging |
