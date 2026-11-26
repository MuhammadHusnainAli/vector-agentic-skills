# Deploy and CI

## Stages and accounts

- Separate AWS accounts for dev, staging and prod (AWS Organizations); stages map to accounts, not just name prefixes.
- Ephemeral preview stages per pull request in a dev account, removed on merge.
- Stage-specific values in params/SSM, never `if stage == prod` logic in code.

## Gradual deployments

- Lambda aliases with CodeDeploy: `Canary10Percent5Minutes`, `Linear10PercentEvery1Minute`, or `AllAtOnce` for dev.
- Rollback alarms: error rate, p99 duration, business metrics (failed payments).
- Pre/post traffic hooks run smoke tests against the new version before shifting traffic.

## GitHub Actions with OIDC

```yaml
permissions: { id-token: write, contents: read }
jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: prod                      # protection rules and reviewers
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with: { role-to-assume: arn:aws:iam::222222222222:role/deploy-orders, aws-region: eu-west-1 }
      - run: npm ci && npm test
      - run: npx serverless deploy --stage prod
```
The deploy role trusts only this repository and environment (`token.actions.githubusercontent.com:sub` condition).

## Monorepos

One service per stack with its own config; shared code as internal packages bundled per function; deploy only changed
services (path filters); cross-stack references via SSM parameters or stack outputs, not hard-coded ARNs.

## Migrating between tools

| From -> To | Approach |
|------------|----------|
| Serverless Framework -> SAM/CDK | Recreate resources, import stateful ones (tables, buckets) with CloudFormation resource import, retain on delete |
| SAM -> CDK | `CfnInclude` the template, then refactor to constructs incrementally |
| Any -> SST | Adopt for new services; keep existing stacks until rewritten |

Always set `DeletionPolicy: Retain` on stateful resources before moving them between stacks.
