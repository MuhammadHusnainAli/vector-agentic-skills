---
name: azure-identity-rbac-designer
description: "Design identity-first access on Azure so applications and pipelines run without secrets: Microsoft Entra ID concepts, system- and user-assigned managed identities and when each fits, DefaultAzureCredential and ManagedIdentityCredential in Python, workload identity federation for GitHub Actions, Azure DevOps and AKS, the RBAC model (scopes, inheritance, deny assignments), least-privilege built-in data-plane roles for Storage, Service Bus, Event Hubs, Key Vault, Cosmos DB, ACR, App Configuration, Azure OpenAI and Monitor, Key Vault in RBAC mode with references and rotation, PIM, ABAC conditions, Entra authentication for Azure SQL and PostgreSQL, and switching off shared keys and SAS. Prints the least-privilege role and exact az role assignment command for a need, and audits role-assignment exports for Owner, Contributor and User Access Administrator on service principals or at subscription scope. Use when designing or reviewing access for Azure workloads."
metadata:
  category: cloud
  subcategory: azure
  version: "1.0.0"
---

# Azure Identity and RBAC Designer

The safest secret is the one that doesn't exist. On Azure, an app running on Functions, Container Apps, App Service,
AKS or a VM can get tokens for Storage, Service Bus, Key Vault, Azure SQL and most other services from its managed
identity, and a CI pipeline can deploy with a federated credential instead of a client secret. What remains is giving
each identity the smallest role at the smallest scope. Over-privilege is the default failure mode: Contributor on the
subscription "to make it work", Owner for a deployment pipeline, shared account keys still enabled long after the app
moved to identities. This skill designs the identities, picks the roles, writes the commands and audits what exists.

## Trigger Conditions

Activate this skill when the user:
- Connects an app to Azure services without connection strings or keys
- Chooses between system- and user-assigned managed identities, or debugs `DefaultAzureCredential` failures
- Sets up GitHub Actions / Azure DevOps / AKS to authenticate with workload identity federation
- Asks which role an identity needs, or reviews role assignments for least privilege
- Moves Key Vault from access policies to RBAC, sets up Key Vault references, or rotates secrets
- Wants to disable storage shared keys, SAS or local auth on Service Bus / Event Hubs / Cosmos DB / App Insights

Where identities get attached: [azure-functions-app-developer](../azure-functions-app-developer/SKILL.md),
[azure-container-apps-deployer](../azure-container-apps-deployer/SKILL.md),
[azure-app-service-deployer](../azure-app-service-deployer/SKILL.md). Role assignments in code:
[azure-bicep-iac-writer](../azure-bicep-iac-writer/SKILL.md). CI federation details:
[azure-functions-cicd-pipeline](../azure-functions-cicd-pipeline/SKILL.md).

## Concepts

| Term | Meaning |
|------|---------|
| Tenant | One Microsoft Entra ID directory; subscriptions trust exactly one tenant |
| App registration | The global definition of an application (in its home tenant): redirect URIs, exposed API scopes, credentials |
| Service principal (enterprise app) | The app's identity *in a tenant*; this is what gets roles. Created from an app registration, or automatically for a managed identity |
| Managed identity | A service principal whose credentials Azure manages and rotates; no secret ever leaves Azure |
| Federated credential | Trust from an app registration or user-assigned identity to an external token issuer (GitHub, Azure DevOps, Kubernetes) for a specific subject |
| Role definition | A set of allowed `actions` (control plane) and `dataActions` (data plane) |
| Role assignment | principal + role definition + scope. Scopes: management group > subscription > resource group > resource; assignments inherit downward |
| Deny assignment | Blocks actions regardless of roles (created by deployment stacks, managed apps, Blueprints) |

Control plane (`actions`) manages resources: create a storage account. Data plane (`dataActions`) uses them: read a
blob. **Owner and Contributor grant no data-plane access** to blobs, queues, secrets or messages; apps need data roles.

## System- vs User-Assigned

| | System-assigned | User-assigned |
|--|-----------------|---------------|
| Lifecycle | Created and deleted with the resource | Independent resource |
| Sharing | One resource | Many resources (all replicas, slots, jobs of one app) |
| Available before the resource exists | No | Yes: grant AcrPull and Key Vault roles before the first deploy |
| Good for | Simple single resources | Container Apps (image pull at create time), apps recreated by IaC, fleets that share access, Flex Consumption with several apps |

Prefer one user-assigned identity per application (not per resource, not one for everything). Code using a user-assigned
identity must say which one: `ManagedIdentityCredential(client_id=...)` or `AZURE_CLIENT_ID`.

## Python: getting tokens

```python
from azure.identity import DefaultAzureCredential, ManagedIdentityCredential
from azure.storage.blob import BlobServiceClient

# Local dev: az login / azd auth login. Azure: managed identity. Same code.
credential = DefaultAzureCredential()                       # set AZURE_CLIENT_ID for a user-assigned identity
blobs = BlobServiceClient("https://stordersprod.blob.core.windows.net", credential=credential)

# Production-only, explicit and faster (no probing of developer credentials):
credential = ManagedIdentityCredential(client_id="00000000-0000-0000-0000-000000000000")
```

- `AZURE_TOKEN_CREDENTIALS=prod` limits `DefaultAzureCredential` to Environment, Workload Identity and Managed Identity
  credentials; `dev` to developer tools; or name one credential (e.g. `ManagedIdentityCredential`). With
  `DefaultAzureCredential(require_envvar=True)` the variable must be set, so production never falls back to a developer
  login by accident.
- Create one credential per process and reuse it; it caches tokens. In async code use `azure.identity.aio` and close it.
- Connection settings for Functions bindings use the identity form: `AzureWebJobsStorage__accountName`,
  `ServiceBusConnection__fullyQualifiedNamespace` (plus `__clientId` and `__credential=managedidentity` for
  user-assigned).

## Workflow

```
1. INVENTORY  -> list every caller (app, job, pipeline, human group) and every resource it touches, with read/write/manage
2. IDENTITIES -> one user-assigned identity per app; federated credentials for CI; groups (not users) for humans
3. ROLES      -> scripts/role_finder.py for each need: least-privilege built-in role at the narrowest scope
4. ASSIGN     -> az role assignment create --assignee-object-id --assignee-principal-type ... (or Bicep with guid names)
5. CODE       -> DefaultAzureCredential / ManagedIdentityCredential; identity-based binding settings
6. LOCK DOWN  -> disable shared keys, SAS, local auth once traffic uses identities; Key Vault RBAC mode
7. AUDIT      -> az role assignment list --all > ra.json; scripts/role_finder.py --audit ra.json; PIM for humans
```

## Assigning Roles

```bash
PRINCIPAL=$(az identity show -g rg -n id-orders-api --query principalId -o tsv)
az role assignment create \
  --assignee-object-id $PRINCIPAL --assignee-principal-type ServicePrincipal \
  --role "Azure Service Bus Data Receiver" \
  --scope $(az servicebus queue show -g rg --namespace-name sb-orders --name orders --query id -o tsv)
```

- Use `--assignee-object-id` + `--assignee-principal-type` for identities and service principals: it skips a Graph
  lookup and avoids failures while a new identity replicates.
- Narrowest practical scope: the queue, the container, the vault; resource group when an app owns everything in it.
- New assignments can take several minutes to apply (cached tokens keep old permissions until they refresh). Retry; don't
  escalate the role.
- Cosmos DB data access uses its own RBAC: `az cosmosdb sql role assignment create` with the built-in data reader
  (`00000000-0000-0000-0000-000000000001`) or contributor (`...0002`) definition.

## Review Codes

| Code | Severity | Check (`--audit` on a role-assignment export) |
|------|----------|------|
| RBAC001 | high | Owner assigned to a service principal or managed identity |
| RBAC002 | high | User Access Administrator assigned to a service principal (can grant itself anything) |
| RBAC003 | medium | Contributor assigned to a service principal at subscription or management-group scope |
| RBAC004 | medium | Any privileged role (Owner, Contributor, User Access Administrator, RBAC Administrator) given directly to a user at subscription scope (use groups + PIM) |
| RBAC005 | low | Assignment to a principal that no longer exists (`principalName` empty / unknown type) |

Design-review checks without a script: data roles missing (app given Contributor instead), shared keys still enabled,
secrets stored where an identity would do, Key Vault still on access policies.

## Output

Identity design (which identities, assigned where), a role table (principal, role, scope, reason), the commands or
Bicep, Python credential code and settings, lock-down steps, and audit findings.

## Scripts

```bash
python scripts/role_finder.py --service storage-blob --access read          # least-privilege role + command
python scripts/role_finder.py --service servicebus --access write --scope "<queue resource ID>" --principal-id <objectId>
python scripts/role_finder.py --needs needs.json                             # many needs at once
python scripts/role_finder.py --list                                         # services and access levels known
az role assignment list --all -o json > ra.json
python scripts/role_finder.py --audit ra.json                                # flag over-privileged assignments
```

`scripts/role_finder.py` maps service + access level to built-in roles (names and definition IDs from the Azure built-in
roles reference, Dec 2026) and prints the `az role assignment create` command; `--audit` checks an export. Standard library
only. Exit 0 ok, 1 audit findings (high/medium), 2 bad input or unknown service.

## Additional Resources

| File | Content |
|------|---------|
| [roles-reference.md](references/roles-reference.md) | Least-privilege role table per service, Key Vault RBAC and references, disabling local auth per service, Entra auth for Azure SQL and PostgreSQL |
| [federation-and-governance.md](references/federation-and-governance.md) | Workload identity federation for GitHub, Azure DevOps and AKS; PIM; ABAC conditions; custom roles; auditing and troubleshooting |
