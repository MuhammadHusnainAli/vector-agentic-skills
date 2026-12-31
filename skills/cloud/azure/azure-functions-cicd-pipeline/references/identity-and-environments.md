# Pipeline Identity and Environments

## Options for logging in to Azure

| Option | Secret stored? | Use |
|--------|----------------|-----|
| OIDC + user-assigned managed identity | No | Default for GitHub Actions; the identity lives in Azure next to the app |
| OIDC + app registration (service principal) | No | When identities must be managed in Entra ID, or multi-tenant |
| Azure DevOps service connection, workload identity federation | No | Default for Azure Pipelines |
| Service principal + client secret | Yes (expires) | Legacy; migrate |
| Publish profile | Yes (basic auth) | Avoid; requires SCM basic auth enabled on the app |

## Federated credential subjects (GitHub)

| Subject | Matches |
|---------|---------|
| `repo:ORG/REPO:environment:production` | Jobs with `environment: production` (recommended: ties login to protection rules) |
| `repo:ORG/REPO:ref:refs/heads/main` | Jobs on the main branch without an environment |
| `repo:ORG/REPO:pull_request` | PR workflows (use only for read-only what-if/plan) |
| `repo:ORG/REPO:ref:refs/tags/v*` | Not supported as a wildcard; create per tag or use environments |

When a job declares an environment, its token subject is the environment one, so a credential for
`ref:refs/heads/main` won't match it. One identity per environment keeps prod credentials out of dev jobs.

```bash
az identity federated-credential create --identity-name id-gh-orders-prod --resource-group rg-orders-prod \
  --name gh-production --issuer https://token.actions.githubusercontent.com \
  --subject repo:contoso/orders:environment:production --audiences api://AzureADTokenExchange
```

App registration variant:

```bash
az ad app federated-credential create --id <APP_OBJECT_ID> --parameters '{
  "name": "gh-production",
  "issuer": "https://token.actions.githubusercontent.com",
  "subject": "repo:contoso/orders:environment:production",
  "audiences": ["api://AzureADTokenExchange"]
}'
```

## Roles for the deploy identity

| Pipeline does | Role | Scope |
|---------------|------|-------|
| Deploy code | Website Contributor | The function app |
| Swap slots | Website Contributor | The function app |
| Deploy Bicep | Contributor | Resource group |
| Bicep assigns roles | Role Based Access Control Administrator (with a condition limiting assignable roles) | Resource group |
| Read Key Vault during deploy | Key Vault Secrets User | The vault |

Deeper RBAC design: [azure-identity-rbac-designer](../../azure-identity-rbac-designer/SKILL.md).

## Azure DevOps service connection (workload identity federation)

Project settings > Service connections > New > Azure Resource Manager > Workload identity federation (automatic or
manual). Automatic creates an app registration with a federated credential for
`sc://<org>/<project>/<connection-name>`. Manual lets you use a managed identity you created and assigned roles to.
Restrict the connection to specific pipelines (Security > Pipeline permissions) and add approvals/checks to the
connection or the environment.

## GitHub environments

- Create `dev`, `test`, `production` under Settings > Environments.
- `production`: required reviewers, prevent self-review, deployment branches limited to `main`, wait timer if needed.
- Put `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `FUNCTIONAPP_NAME` as environment variables so
  the same workflow targets different identities and apps per environment.

## azd pipeline config

For azd projects, `azd pipeline config --provider github` (or `azdo`) creates the identity or service principal,
federated credentials, role assignments and repository variables, then commits a workflow that runs
`azd provision` + `azd deploy`. Review the role it grants (often Contributor + User Access Administrator on the
subscription) and narrow it for production.

## Settings and secrets in pipelines

- App settings belong in IaC or `az functionapp config appsettings set`, not in the package.
- Secrets live in Key Vault, referenced from app settings (`@Microsoft.KeyVault(SecretUri=...)`); the pipeline never
  sees them.
- Never `echo` a secret; masking misses base64 or URL-encoded forms.
