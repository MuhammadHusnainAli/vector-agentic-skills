---
name: serverless-framework-config-writer
description: "Write production serverless infrastructure configuration with the Serverless Framework (serverless.yml v4), AWS SAM, SST or AWS CDK: per-stage parameters, per-function least-privilege IAM, event sources with correct failure settings (SQS batch failures, DLQs, stream bisect, API Gateway throttling), arm64 and memory/timeout defaults, bundling with esbuild, environment variables vs SSM/Secrets Manager, VPC configuration, provisioned concurrency on aliases, log retention, alarms, tags, gradual deployments with CodeDeploy canaries and rollback alarms, monorepo layouts and CI/CD with OIDC. Reviews configs for wildcard IAM, shared roles across functions, secrets in plain text, missing DLQs, SQS visibility shorter than function timeouts, unlimited log retention, no alarms and all-at-once production deploys. Use when writing or reviewing serverless.yml, template.yaml, SST or CDK stacks for serverless backends."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Serverless Framework Config Writer

Most serverless production incidents trace back to configuration, not code: one IAM role with `"*"` shared by every
function, an SQS visibility timeout shorter than the function timeout, logs kept forever at full price, and a deploy that
switched 100% of traffic to a broken version at once. This skill writes infrastructure-as-code for serverless backends
with safe defaults, per-function permissions, failure handling on every event source, and canary deployments that roll
back on alarms.

## Trigger Conditions

Activate this skill when the user:
- Writes or reviews `serverless.yml`, SAM `template.yaml`, SST or CDK stacks for Lambda-based backends
- Sets up stages, secrets, IAM, event sources, alarms or CI/CD for serverless apps
- Migrates between Serverless Framework, SAM, SST and CDK

Function code: [aws-lambda-function-writer](../aws-lambda-function-writer/SKILL.md). Latency: [serverless-cold-start-optimizer](../serverless-cold-start-optimizer/SKILL.md). Workflows:
[step-functions-workflow-designer](../step-functions-workflow-designer/SKILL.md).

## Tool Choice

| Tool | Fits | Notes |
|------|------|-------|
| Serverless Framework v4 | Teams already on it, multi-provider plugins | v4 requires a license for larger organisations; built-in esbuild |
| AWS SAM | AWS-native, CloudFormation-first, local testing (`sam local`) | Gradual deployments built in (`DeploymentPreference`) |
| AWS CDK | Complex infrastructure in TypeScript/Python, reusable constructs | Full programming language, synthesises CloudFormation |
| SST | Full-stack TypeScript apps (Next.js, APIs) | Live Lambda dev; v3 runs on Pulumi/Terraform providers |
| Terraform | Organisation standard on Terraform | More wiring for packaging and deploys |

## Workflow

```
1. DEFAULTS  -> runtime, arm64, memory, timeout, log retention, tags at provider level (references/config-templates.md)
2. STAGES    -> params per stage; separate AWS accounts for prod
3. IAM       -> one role per function, least-privilege statements scoped to ARNs
4. EVENTS    -> SQS (batch failures, visibility >= 6x timeout, DLQ), streams (bisect, retries, destinations), HTTP (throttling, auth)
5. SECRETS   -> SSM/Secrets Manager references resolved at runtime with caching, never plaintext in config
6. DEPLOY    -> aliases + canary/linear deployments with alarm rollback; CI with OIDC roles (references/deploy-and-ci.md)
7. OBSERVE   -> alarms (errors, throttles, duration, DLQ depth, iterator age), dashboards, tracing
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SF001 | high | Wildcard actions/resources or one shared role for all functions |
| SF002 | high | Secrets as plaintext environment variables or committed in config |
| SF003 | high | SQS visibility timeout below 6x function timeout; no DLQ/redrive |
| SF004 | medium | Async/stream sources without on-failure destinations, bisect or retry limits |
| SF005 | medium | Production deploys all-at-once without alarms and rollback |
| SF006 | medium | Log groups without retention; no alarms |
| SF007 | medium | Long-lived AWS keys in CI instead of OIDC role assumption |
| SF008 | low | x86 and default memory everywhere; no tags for cost allocation |

## Output

Complete configuration for the chosen tool, per-function IAM, event source settings, stage parameters, alarms,
deployment strategy, CI pipeline and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [config-templates.md](references/config-templates.md) | serverless.yml v4, SAM and CDK templates with safe defaults, IAM, SQS/stream events, secrets, alarms |
| [deploy-and-ci.md](references/deploy-and-ci.md) | Stages and accounts, canary deployments, GitHub Actions with OIDC, monorepos, migration between tools |
