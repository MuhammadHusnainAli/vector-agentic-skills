# Workload identity federation, PIM, conditions and audits

## GitHub Actions -> Azure without secrets

```bash
# 1. Identity for the pipeline (a user-assigned managed identity works; an app registration is the alternative)
az identity create -g rg-cicd -n id-gh-orders
CLIENT_ID=$(az identity show -g rg-cicd -n id-gh-orders --query clientId -o tsv)
PRINCIPAL=$(az identity show -g rg-cicd -n id-gh-orders --query principalId -o tsv)

# 2. Trust GitHub's OIDC tokens for one repo + environment (the subject must match exactly)
az identity federated-credential create -g rg-cicd --identity-name id-gh-orders --name gh-orders-production \
  --issuer https://token.actions.githubusercontent.com \
  --subject repo:contoso/orders:environment:production \
  --audiences api://AzureADTokenExchange

# 3. Least-privilege role at the target scope
az role assignment create --assignee-object-id $PRINCIPAL --assignee-principal-type ServicePrincipal \
  --role "Website Contributor" --scope $(az functionapp show -g rg-orders-prod -n func-orders --query id -o tsv)
```

Workflow side: `permissions: id-token: write`, then `azure/login@v2` with `client-id`, `tenant-id`, `subscription-id`
(repository variables, not secrets). Subject formats:

| Trigger | Subject |
|---------|---------|
| Job with `environment: production` | `repo:<org>/<repo>:environment:production` |
| Push to a branch (no environment) | `repo:<org>/<repo>:ref:refs/heads/main` |
| Pull request | `repo:<org>/<repo>:pull_request` |
| Tag | `repo:<org>/<repo>:ref:refs/tags/v1.2.3` |

Prefer environment subjects: GitHub environments add required reviewers and branch rules, so only approved jobs can
obtain the token. Use separate identities for production and non-production. Flexible federated credentials (claims
matching with wildcards) exist for app registrations when one credential must cover many branches; keep them narrow.

## Azure DevOps

Create an Azure Resource Manager service connection with **Workload identity federation (automatic)**; Azure DevOps
creates the app registration and federated credential (`sc://<org>/<project>/<connection>`). Convert old secret-based
connections in the service connection page ("Convert"). Scope the connection to a resource group, grant the least
role there, and add approvals/checks on the connection and environments.

## AKS workload identity

```bash
az aks update -g rg -n aks --enable-oidc-issuer --enable-workload-identity
ISSUER=$(az aks show -g rg -n aks --query oidcIssuerProfile.issuerUrl -o tsv)
az identity federated-credential create -g rg --identity-name id-orders-api --name aks-orders \
  --issuer $ISSUER --subject system:serviceaccount:orders:orders-api --audiences api://AzureADTokenExchange
```

Annotate the Kubernetes service account with `azure.workload.identity/client-id: <client-id>` and label pods with
`azure.workload.identity/use: "true"`. `DefaultAzureCredential` picks up `WorkloadIdentityCredential` automatically. A
user-assigned identity allows a limited number of federated credentials; AKS identity bindings (with
`WorkloadIdentityCredential(enable_azure_proxy=True)`) let many clusters share one identity.

## Humans: groups, PIM and break-glass

- Assign roles to Entra groups, never to individual users. Group membership is the access review unit.
- Privileged roles (Owner, User Access Administrator, Contributor on production) are **eligible** through Privileged
  Identity Management: just-in-time activation with justification, MFA, approval and a time limit.
- Keep two cloud-only break-glass accounts excluded from Conditional Access, monitored with alerts on sign-in.
- Developers get Reader on production plus data-plane read where needed for support; writes go through pipelines.

## Conditions (ABAC) and constrained delegation

- Storage data roles accept conditions, e.g. Storage Blob Data Reader only for blobs with index tag `project=orders` or
  only in container `invoices`. Useful when one account serves several tenants or teams.
- **Role Based Access Control Administrator** with a condition lets a pipeline create role assignments only for listed
  roles (for example AcrPull and Key Vault Secrets User) and only for service principals. Use it instead of Owner or
  User Access Administrator for IaC pipelines.

```bash
az role assignment create --assignee-object-id $PRINCIPAL --assignee-principal-type ServicePrincipal \
  --role "Role Based Access Control Administrator" --scope /subscriptions/<sub>/resourceGroups/rg-orders-prod \
  --condition-version 2.0 \
  --condition "((!(ActionMatches{'Microsoft.Authorization/roleAssignments/write'})) OR (@Request[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {7f951dda-4ed3-4680-a7ca-43fe172d538d, 4633458b-17de-408a-b874-0445c86b69e6}))"
```

## Custom roles

Only when no built-in role fits. Start from the closest built-in definition (`az role definition list --name "..."`),
remove actions, set `AssignableScopes` to the resource groups that need it, and version it in source control. Avoid
wildcards in `dataActions`.

## Auditing

```bash
az role assignment list --all -o json > ra.json                      # everything visible to you in the subscription
python scripts/role_finder.py --audit ra.json
az role assignment list --assignee <objectId> --all -o table          # what one identity can do
az monitor activity-log list --offset 7d \
  --query "[?operationName.value=='Microsoft.Authorization/roleAssignments/write'].{when:eventTimestamp, who:caller, scope:resourceId}" -o table
```

Run access reviews for groups with privileged roles, alert on role-assignment writes at subscription scope (Activity Log
alert), and remove assignments whose `principalType` is `Unknown` (deleted principals).

## Troubleshooting

| Error | Cause | Fix |
|-------|-------|-----|
| `AuthorizationPermissionMismatch` (Storage 403) | Identity has Contributor/Owner but no data role | Assign Storage Blob/Queue/Table Data role |
| `DefaultAzureCredential failed to retrieve a token` locally | Not logged in, wrong tenant, or `AZURE_TOKEN_CREDENTIALS=prod` | `az login --tenant <id>`; unset or set `dev` locally |
| Works locally, 403 in Azure | Locally your user had the role; the app identity doesn't | Assign the role to the managed identity |
| `ManagedIdentityCredential: no identity` with user-assigned | Client ID not specified | `AZURE_CLIENT_ID` or `client_id=` (or `__clientId` in Functions settings) |
| `AADSTS70021: No matching federated identity record` | Subject in the token differs from the federated credential | Compare the workflow's environment/branch with the subject string |
| 403 right after assigning | Propagation and token caching | Wait a few minutes; restart the app to drop cached tokens |
