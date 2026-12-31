# Container Apps: deploy commands and templates

Commands verified against the Azure Container Apps docs (Dec 2026). Variables are bash; in PowerShell use `$RG = "..."`
and backticks for line continuation (see [azure-cli-tooling-guide](../../azure-cli-tooling-guide/SKILL.md)).

## 1. Environment, registry and identity

```bash
RG=rg-orders-prod; LOC=westeurope; ENV=cae-orders-prod; ACR=acrordersprod; APP=orders-api; UAMI=id-orders-api

az group create -n $RG -l $LOC
az extension add --name containerapp --upgrade

# Environment (gets a Consumption profile by default). Internal + VNet variant:
#   --infrastructure-subnet-resource-id <SUBNET_ID> --internal-only true
az containerapp env create -g $RG -n $ENV -l $LOC

# Optional Dedicated profile for steady or large workloads
az containerapp env workload-profile list-supported -l $LOC -o table
az containerapp env workload-profile add -g $RG -n $ENV \
  --workload-profile-name d4 --workload-profile-type D4 --min-nodes 1 --max-nodes 3

# Registry without the admin user
az acr create -g $RG -n $ACR --sku Standard --admin-enabled false

# User-assigned identity: created before the app, so it can pull the first image
az identity create -g $RG -n $UAMI
UAMI_ID=$(az identity show -g $RG -n $UAMI --query id -o tsv)
UAMI_PRINCIPAL=$(az identity show -g $RG -n $UAMI --query principalId -o tsv)
ACR_ID=$(az acr show -n $ACR --query id -o tsv)
az role assignment create --assignee-object-id $UAMI_PRINCIPAL --assignee-principal-type ServicePrincipal \
  --role AcrPull --scope $ACR_ID
```

Role assignments take a few minutes to propagate; a first deploy right after can fail with an image pull error. Wait and
retry rather than switching to admin credentials.

## 2. Build and create the app

```bash
TAG=$(git rev-parse --short HEAD)
az acr build -r $ACR -t $APP:$TAG .          # cloud build; no local Docker needed

az containerapp create -g $RG -n $APP --environment $ENV \
  --image $ACR.azurecr.io/$APP:$TAG \
  --user-assigned $UAMI_ID --registry-identity $UAMI_ID --registry-server $ACR.azurecr.io \
  --ingress external --target-port 8000 --transport auto \
  --cpu 0.5 --memory 1.0Gi \
  --min-replicas 1 --max-replicas 10 \
  --scale-rule-name http-rule --scale-rule-type http --scale-rule-http-concurrency 50 \
  --secrets "db-password=keyvaultref:https://kv-orders.vault.azure.net/secrets/db-password,identityref:$UAMI_ID" \
  --env-vars "DB_PASSWORD=secretref:db-password" "FASTAPI_PUBLIC_URL=https://orders.example.com" \
  --revisions-mode single

# Later releases: new image -> new revision
az containerapp update -g $RG -n $APP --image $ACR.azurecr.io/$APP:$TAG
```

`az containerapp up` does all of the above with defaults in one command and is fine for a developer environment:

```bash
az containerapp up -n $APP -g $RG -l $LOC --environment $ENV --source . --ingress external --target-port 8000
```

When the Dockerfile has `EXPOSE`, `up` takes ingress and target port from it. Redeploying with `up` needs the same
`--resource-group` and `--environment`.

## 3. YAML template (az containerapp create/update --yaml)

```yaml
location: westeurope
identity:
  type: UserAssigned
  userAssignedIdentities:
    /subscriptions/<SUB>/resourceGroups/rg-orders-prod/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-orders-api: {}
properties:
  environmentId: /subscriptions/<SUB>/resourceGroups/rg-orders-prod/providers/Microsoft.App/managedEnvironments/cae-orders-prod
  workloadProfileName: Consumption
  configuration:
    activeRevisionsMode: Single
    ingress:
      external: true
      targetPort: 8000
      transport: auto
      allowInsecure: false
    registries:
      - server: acrordersprod.azurecr.io
        identity: /subscriptions/<SUB>/resourceGroups/rg-orders-prod/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-orders-api
    secrets:
      - name: db-password
        keyVaultUrl: https://kv-orders.vault.azure.net/secrets/db-password
        identity: /subscriptions/<SUB>/resourceGroups/rg-orders-prod/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id-orders-api
  template:
    containers:
      - name: api
        image: acrordersprod.azurecr.io/orders-api:3f2c1ab
        command: ["fastapi", "run", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
        resources:
          cpu: 0.5
          memory: 1Gi
        env:
          - name: DB_PASSWORD
            secretRef: db-password
          - name: FASTAPI_PUBLIC_URL
            value: https://orders.example.com
        probes:
          - type: Startup
            httpGet: {path: /health/startup, port: 8000}
            periodSeconds: 5
            failureThreshold: 30
          - type: Readiness
            httpGet: {path: /health/ready, port: 8000}
            periodSeconds: 10
            failureThreshold: 3
          - type: Liveness
            httpGet: {path: /health/live, port: 8000}
            periodSeconds: 10
            failureThreshold: 3
    scale:
      minReplicas: 1
      maxReplicas: 10
      rules:
        - name: http-rule
          http:
            metadata:
              concurrentRequests: "50"
```

```bash
az containerapp create -g $RG -n $APP --environment $ENV --yaml app.yaml
python scripts/containerapp_yaml_lint.py app.yaml --expect-port 8000
```

## 4. Scale rules for workers (KEDA)

```yaml
scale:
  minReplicas: 0
  maxReplicas: 20
  rules:
    - name: orders-queue
      custom:
        type: azure-servicebus
        metadata:
          namespace: sb-orders-prod
          queueName: orders
          messageCount: "20"
        identity: /subscriptions/<SUB>/.../userAssignedIdentities/id-orders-worker
        # The scaler reads queue runtime metadata; the KEDA azure-servicebus scaler docs list
        # Azure Service Bus Data Owner for that. The app code itself only needs Data Receiver.
```

A worker with no ingress and `minReplicas: 0` costs nothing while the queue is empty; that is the point. Choose
`messageCount` from how many messages one replica processes concurrently.

## 5. Jobs

```bash
# Scheduled job (cron, UTC)
az containerapp job create -g $RG -n nightly-report --environment $ENV \
  --trigger-type Schedule --cron-expression "0 2 * * *" \
  --replica-timeout 1800 --replica-retry-limit 1 --parallelism 1 --replica-completion-count 1 \
  --image $ACR.azurecr.io/report:$TAG --cpu 0.5 --memory 1.0Gi

# Manual job, e.g. database migrations before a release
az containerapp job create -g $RG -n migrate --environment $ENV --trigger-type Manual \
  --replica-timeout 600 --replica-retry-limit 0 --parallelism 1 --replica-completion-count 1 \
  --image $ACR.azurecr.io/$APP:$TAG --cpu 0.5 --memory 1.0Gi --command "alembic" "upgrade" "head"
az containerapp job start -g $RG -n migrate
az containerapp job execution list -g $RG -n migrate -o table
```

Event-driven jobs use `--trigger-type Event` with `--min-executions`, `--max-executions`, `--polling-interval` and a
KEDA `--scale-rule-*`. Give jobs the same identity-based registry pull as the app (`--registry-identity`).

## 6. Custom domain with a managed certificate

```bash
# DNS first: CNAME orders.example.com -> <app FQDN>, plus TXT asuid.orders = <environment custom domain verification ID>
az containerapp hostname add -g $RG -n $APP --hostname orders.example.com
az containerapp hostname bind -g $RG -n $APP --hostname orders.example.com --environment $ENV --validation-method CNAME
```

Apex domains use `--validation-method HTTP` with an A record. After binding, update `FASTAPI_PUBLIC_URL` (or the MCP
allowed hosts) to the custom domain.

## 7. Session affinity (stateful MCP only)

```yaml
configuration:
  activeRevisionsMode: Single
  ingress:
    stickySessions:
      affinity: sticky
```

Affinity works only in single revision mode with HTTP ingress. Prefer stateless servers; affinity spreads load unevenly.
