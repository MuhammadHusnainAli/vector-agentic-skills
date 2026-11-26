# Config Templates

## serverless.yml (v4)

```yaml
service: orders
frameworkVersion: "4"

provider:
  name: aws
  runtime: nodejs22.x
  architecture: arm64
  memorySize: 1024
  timeout: 10
  logRetentionInDays: 30
  tracing: { lambda: true }
  stackTags: { service: orders, team: payments }
  environment:
    STAGE: ${sls:stage}
    TABLE: !Ref OrdersTable
    SECRET_ARN: ${param:paymentSecretArn}         # resolve the secret at runtime, not at deploy time

build:
  esbuild: { bundle: true, minify: true, sourcemap: { type: linked } }

stages:
  default:
    params: { paymentSecretArn: arn:aws:secretsmanager:eu-west-1:111111111111:secret:dev/payments }
  prod:
    params: { paymentSecretArn: arn:aws:secretsmanager:eu-west-1:222222222222:secret:prod/payments }

functions:
  processOrder:
    handler: src/process.handler
    timeout: 30
    iamRoleStatementsName: orders-process
    iamRoleStatements:                              # per-function roles (plugin or v4 iam.role per function)
      - Effect: Allow
        Action: [dynamodb:PutItem, dynamodb:UpdateItem]
        Resource: !GetAtt OrdersTable.Arn
      - Effect: Allow
        Action: [secretsmanager:GetSecretValue]
        Resource: ${param:paymentSecretArn}
    events:
      - sqs:
          arn: !GetAtt OrdersQueue.Arn
          batchSize: 10
          maximumBatchingWindow: 2
          functionResponseType: ReportBatchItemFailures
          maximumConcurrency: 50                     # protects the database

resources:
  Resources:
    OrdersQueue:
      Type: AWS::SQS::Queue
      Properties:
        VisibilityTimeout: 180                       # 6 x 30 s timeout
        RedrivePolicy: { deadLetterTargetArn: !GetAtt OrdersDLQ.Arn, maxReceiveCount: 5 }
    OrdersDLQ:
      Type: AWS::SQS::Queue
      Properties: { MessageRetentionPeriod: 1209600 }
    OrdersDLQAlarm:
      Type: AWS::CloudWatch::Alarm
      Properties:
        Namespace: AWS/SQS
        MetricName: ApproximateNumberOfMessagesVisible
        Dimensions: [{ Name: QueueName, Value: !GetAtt OrdersDLQ.QueueName }]
        Statistic: Maximum
        Period: 60
        EvaluationPeriods: 1
        Threshold: 0
        ComparisonOperator: GreaterThanThreshold
    OrdersTable:
      Type: AWS::DynamoDB::Table
      Properties:
        BillingMode: PAY_PER_REQUEST
        AttributeDefinitions: [{ AttributeName: pk, AttributeType: S }]
        KeySchema: [{ AttributeName: pk, KeyType: HASH }]
        PointInTimeRecoverySpecification: { PointInTimeRecoveryEnabled: true }
```

## AWS SAM

```yaml
Globals:
  Function:
    Runtime: python3.13
    Architectures: [arm64]
    MemorySize: 1024
    Timeout: 10
    Tracing: Active
    AutoPublishAlias: live
    DeploymentPreference:
      Type: Canary10Percent5Minutes
      Alarms: [!Ref ErrorsAlarm]

Resources:
  ProcessOrder:
    Type: AWS::Serverless::Function
    Properties:
      Handler: app.handler
      Policies:
        - DynamoDBCrudPolicy: { TableName: !Ref OrdersTable }       # SAM policy templates are scoped
      Events:
        Queue:
          Type: SQS
          Properties: { Queue: !GetAtt OrdersQueue.Arn, BatchSize: 10, FunctionResponseTypes: [ReportBatchItemFailures] }
  ProcessOrderLogs:
    Type: AWS::Logs::LogGroup
    Properties: { LogGroupName: !Sub "/aws/lambda/${ProcessOrder}", RetentionInDays: 30 }
```

## CDK (TypeScript)

```ts
const fn = new NodejsFunction(this, "ProcessOrder", {
  entry: "src/process.ts", runtime: Runtime.NODEJS_22_X, architecture: Architecture.ARM_64,
  memorySize: 1024, timeout: Duration.seconds(30), logRetention: RetentionDays.ONE_MONTH, tracing: Tracing.ACTIVE,
});
const dlq = new Queue(this, "OrdersDLQ", { retentionPeriod: Duration.days(14) });
const queue = new Queue(this, "Orders", { visibilityTimeout: Duration.seconds(180), deadLetterQueue: { queue: dlq, maxReceiveCount: 5 } });
fn.addEventSource(new SqsEventSource(queue, { batchSize: 10, reportBatchItemFailures: true, maxConcurrency: 50 }));
table.grantWriteData(fn);                 // grants produce least-privilege statements
```

## Stream sources

```yaml
- stream:
    type: dynamodb
    arn: !GetAtt OrdersTable.StreamArn
    batchSize: 100
    bisectBatchOnFunctionError: true
    maximumRetryAttempts: 3
    maximumRecordAgeInSeconds: 3600
    functionResponseType: ReportBatchItemFailures
    destinations: { onFailure: { arn: !GetAtt StreamFailures.Arn, type: sqs } }
```
