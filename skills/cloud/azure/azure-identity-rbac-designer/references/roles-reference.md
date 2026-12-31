# Least-privilege roles, Key Vault and local-auth lock-down

Role names and IDs from the Azure built-in roles reference (Dec 2026). IDs are the same in every tenant.

## Data-plane roles by service

| Service | Read | Write / send | Manage data (incl. ACLs, delete containers) |
|---------|------|--------------|----------------------------------|
| Blob Storage | Storage Blob Data Reader `2a2b9908-6ea1-4ae2-8e65-a410df84e7d1` | Storage Blob Data Contributor `ba92f5b4-2d11-453d-a403-e96b0029c9fe` | Storage Blob Data Owner `b7e6dc6d-f1e8-4753-8033-0f276bb0955b` |
| Queue Storage | Storage Queue Data Reader `19e7f393-937e-4f77-808e-94535e297925` | Message Sender `c6a89b2d-59bc-44d0-9896-0f6e12d7b80a` / Message Processor `8a0f0c08-91a1-4084-bc3d-661d67233fed` | Storage Queue Data Contributor `974c5e8b-45b9-4653-ba55-5f855dd0fb88` |
| Table Storage | Storage Table Data Reader `76199698-9eea-4c19-bc75-cec21354c6b6` | Storage Table Data Contributor `0a9a7e1f-b9d0-4cc4-a60d-0319b160aaa3` | (same) |
| Service Bus | Azure Service Bus Data Receiver `4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0` | Azure Service Bus Data Sender `69a216fc-b8fb-44d8-bc22-1f3c2cd27a39` | Azure Service Bus Data Owner `090c5cfd-751d-490a-894a-3ce6f1109419` |
| Event Hubs | Azure Event Hubs Data Receiver `a638d3c7-ab3a-418d-83e6-5f17a39d4fde` | Azure Event Hubs Data Sender `2b629674-e913-4c01-ae53-ef4638d8f975` | Azure Event Hubs Data Owner `f526a384-b230-433a-b45c-95f59c4a2dec` |
| Event Grid (publish) | - | EventGrid Data Sender `d5a91429-5739-47e2-a06b-3470a27159e7` | - |
| Key Vault secrets | Key Vault Secrets User `4633458b-17de-408a-b874-0445c86b69e6` | Key Vault Secrets Officer `b86a8fe4-44ce-4948-aee5-eccb2c155cd7` | Key Vault Administrator `00482a5a-887f-4fb3-b363-3b7fe8e74483` |
| Key Vault keys | Key Vault Crypto User `12338af0-0e69-4776-bea7-57ae8d297424` | Key Vault Crypto Officer `14b46e9e-c2b7-41b4-b07b-48a6ebf60603` | Key Vault Administrator |
| Key Vault certificates | Key Vault Certificate User `db79e9a7-68ee-4b58-9aeb-b90e7c24fcba` | Key Vault Certificates Officer `a4417e6f-fecd-4de8-b567-7b0420556985` | Key Vault Administrator |
| Container Registry | AcrPull `7f951dda-4ed3-4680-a7ca-43fe172d538d` | AcrPush `8311e382-0749-4cb8-b61a-304f252e45ec` | - |
| App Configuration | App Configuration Data Reader `516239f1-63e1-4d78-a4de-a74fb236a071` | App Configuration Data Owner `5ae67dd6-50cb-40e7-96ff-dc2bfa4b606b` | (same) |
| Azure OpenAI / Foundry models | Cognitive Services OpenAI User `5e0bd9bd-7b93-4f28-af87-19fc36ad61bd` | Cognitive Services OpenAI Contributor `a001fd3d-188f-4b5d-821b-7da978bf7442` | - |
| Azure AI Search | Search Index Data Reader `1407120a-92aa-4202-b7e9-c0e197c71c8f` | Search Index Data Contributor `8ebe5a00-799e-43f5-93ac-243d3dce84a7` | - |
| Application Insights (Entra ingestion) | - | Monitoring Metrics Publisher `3913510d-42f4-4e42-8a64-420c390055eb` | - |
| Logs (query) | Log Analytics Reader `73c42c96-874c-492b-b04d-ab87d138a893` / Monitoring Reader `43d0d8ad-25c7-4714-9337-8ba259a9fe05` | - | - |
| Cosmos DB (NoSQL) | Cosmos DB Built-in Data Reader (`00000000-0000-0000-0000-000000000001`, Cosmos SQL RBAC) | Cosmos DB Built-in Data Contributor (`...0002`) | Control plane: Cosmos DB Operator |

Common workload bundles:

| Workload | Roles |
|----------|-------|
| Function App host storage (identity-based `AzureWebJobsStorage`) | Storage Blob Data Owner (Flex deployment container too); + Queue Data Contributor and Table Data Contributor for queue triggers, Durable Functions, blob trigger receipts |
| Service Bus-triggered function | Azure Service Bus Data Receiver on the queue/subscription (+ Sender if it forwards) |
| Container App pulling from ACR | AcrPull on the registry |
| App reading secrets via Key Vault references | Key Vault Secrets User on the vault (or on the individual secret) |
| CI pipeline deploying an app | Website Contributor (App Service/Functions) or Container Apps Contributor, + AcrPush; Contributor on the RG only if it also deploys infrastructure |
| CI pipeline deploying Bicep that creates role assignments | Contributor on the RG + Role Based Access Control Administrator with a condition limiting which roles it may assign |

## Key Vault

- Use the **RBAC permission model** (`--enable-rbac-authorization true`, the default for new vaults). Access policies are
  legacy: no scope below the vault, no PIM, no conditions. Migrate by mapping each policy to the roles above, assigning
  them, then switching the model in a maintenance window.
- Apps prefer identities over Key Vault: a secret you don't have (identity to SQL, Storage, Service Bus) beats one you
  store. Key Vault remains for third-party API keys, certificates, signing keys.
- App Service / Functions references: `@Microsoft.KeyVault(SecretUri=https://<vault>.vault.azure.net/secrets/<name>)`.
  Container Apps: secrets with `keyVaultUrl` + `identity`. Unversioned URIs pick up rotations (App Service refreshes
  within about 24 hours or on restart).
- Rotation: Event Grid `SecretNearExpiry` events trigger a rotation function, or use the provider's dual-key pattern
  (rotate the inactive key, switch, rotate the other).
- Protect the vault: soft delete (always on) and purge protection, private endpoint, diagnostic logs to Log Analytics.

## Turn off local authentication once identities work

| Service | Setting | Command |
|---------|---------|---------|
| Storage | Shared key access off (also kills account-key SAS) | `az storage account update -g rg -n st --allow-shared-key-access false` |
| Service Bus | Local (SAS) auth off | `az servicebus namespace update -g rg -n sb --disable-local-auth true` |
| Event Hubs | Local (SAS) auth off | `az eventhubs namespace update -g rg -n eh --disable-local-auth true` |
| Cosmos DB | Key-based auth off | `az cosmosdb update -g rg -n cosmos --disable-local-auth true` (or `disableLocalAuth` in Bicep) |
| Application Insights | Ingestion only with Entra ID | `DisableLocalAuth: true` on the component + Monitoring Metrics Publisher + `APPLICATIONINSIGHTS_AUTHENTICATION_STRING=Authorization=AAD` |
| Azure SQL | Entra-only authentication | `az sql server ad-only-auth enable -g rg -n sqlserver` |
| ACR | Admin user off | `az acr update -n acr --admin-enabled false` |

Check consumers first: Functions host storage, Azure Files mounts, legacy SDKs, Logic Apps connectors and third-party
tools often still use keys. Storage diagnostic logs (`AuthenticationType` = `AccountKey`/`SAS`) show who.

## Entra authentication for databases

**Azure SQL**: set an Entra admin (a group), create contained users for identities, grant database roles.

```sql
CREATE USER [id-orders-api] FROM EXTERNAL PROVIDER;
ALTER ROLE db_datareader ADD MEMBER [id-orders-api];
ALTER ROLE db_datawriter ADD MEMBER [id-orders-api];
```

Python with `mssql-python`/`pyodbc` (ODBC Driver 18): connection string
`Authentication=ActiveDirectoryMsi;User Id=<client-id-of-user-assigned>` or pass an access token from
`credential.get_token("https://database.windows.net/.default")`.

**PostgreSQL Flexible Server**: enable Entra auth, add the identity as a role with
`select * from pgaadauth_create_principal('id-orders-api', false, false);`, then connect with the token as the password:

```python
token = credential.get_token("https://ossrdbms-aad.database.windows.net/.default").token
conn = psycopg.connect(host=host, dbname="orders", user="id-orders-api", password=token, sslmode="require")
```

Tokens expire (about an hour); with a connection pool, fetch a fresh token when opening a connection (SQLAlchemy
`do_connect` event) rather than once at startup.
