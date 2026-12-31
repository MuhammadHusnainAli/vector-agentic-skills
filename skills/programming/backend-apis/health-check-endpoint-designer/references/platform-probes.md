# Platform Probes

## Kubernetes

```yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 45          # > preStop (10) + drain (20) + flush
      containers:
        - name: api
          ports: [{containerPort: 8000}]
          startupProbe:                          # up to 150 s to start, checked every 5 s
            httpGet: {path: /livez, port: 8000}
            periodSeconds: 5
            failureThreshold: 30
          livenessProbe:
            httpGet: {path: /livez, port: 8000}
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3                  # restart after ~30 s stuck
          readinessProbe:
            httpGet: {path: /readyz, port: 8000}
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          lifecycle:
            preStop:
              sleep: {seconds: 10}               # sleep action (recent Kubernetes); else exec: ["sleep","10"]
```

| Fact | Consequence |
|------|-------------|
| Defaults: period 10 s, timeout 1 s, failureThreshold 3, successThreshold 1 | A 1 s timeout is tight for anything doing I/O |
| Liveness and readiness don't start until the startup probe succeeds | Startup probe absorbs slow boots |
| Endpoint removal and SIGTERM happen concurrently | Without preStop, requests still arrive after the app stopped listening |
| `terminationGracePeriodSeconds` covers preStop plus shutdown | Too short means SIGKILL mid-drain |
| A failing readiness probe on every pod empties the Service | Readiness must not depend on a shared dependency that can fail for all pods at once, unless no pod can serve without it |
| PodDisruptionBudget + `maxUnavailable` | Keep capacity during rollouts and node drains |

gRPC services: `grpc:` probes use the standard `grpc.health.v1.Health` service.

## Azure Container Apps

```yaml
properties:
  template:
    containers:
      - name: api
        image: acme.azurecr.io/orders:1.4.2
        probes:
          - type: Startup
            httpGet: {path: /livez, port: 8000}
            periodSeconds: 5
            failureThreshold: 30
          - type: Liveness
            httpGet: {path: /livez, port: 8000}
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          - type: Readiness
            httpGet: {path: /readyz, port: 8000}
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
```

- With ingress enabled and no probes defined, Container Apps adds default TCP probes on the target port; a TCP probe
  only proves the port is open, so define HTTP probes explicitly.
- Probe settings have platform limits (e.g. `periodSeconds` 1-240, `timeoutSeconds` 1-240, `initialDelaySeconds` 0-60);
  check current limits when setting long startup budgets and use `failureThreshold` for the budget.
- Revisions: a new revision gets traffic only after it is ready (single revision mode), so readiness also gates deploys.
- Scale to zero: the first request waits for startup; keep startup fast or set `minReplicas: 1`.

## Azure App Service (Web Apps, including Linux containers)

- Configure **Health check** with a path (`/readyz`). App Service pings each instance about once a minute; an instance
  failing consecutive pings (default 10, `WEBSITE_HEALTHCHECK_MAXPINGFAILURES` 2-10) is removed from the load balancer,
  and instances that stay unhealthy are replaced after about an hour.
- It only removes instances when the app has 2 or more instances; with one instance there is nothing to fail over to.
- Requests come from the platform with `User-Agent: HealthCheck/1.0`; the path must answer 200-299 without auth
  (or allow that caller), within the timeout.
- Container startup: `WEBSITES_CONTAINER_START_TIME_LIMIT` (seconds) bounds how long the container may take to respond
  on its port before App Service gives up; set it for slow-starting images.
- Deployment slots: warm up the staging slot (`applicationInitialization` or the swap warm-up path settings) before swap.

## AWS Application Load Balancer and ECS

| Setting | Default | Recommendation |
|---------|---------|----------------|
| ALB target group health check interval | 30 s | 10-15 s for faster removal |
| Healthy / unhealthy threshold | 5 / 2 | 3 / 2 |
| Timeout | 5 s | 2-5 s, below interval |
| Success codes | 200 | 200 (or 200-399) |
| Deregistration delay | 300 s | 30-60 s: must exceed the longest request; LB stops new requests and waits for in-flight |
| ECS service `healthCheckGracePeriodSeconds` | 0 | Startup time; ignores ALB failures while booting |
| ECS container `healthCheck` (task definition) | interval 30, timeout 5, retries 3, startPeriod 0 | Liveness-style command (`curl -f http://localhost:8000/livez`); set `startPeriod` for slow boots |

ECS sends SIGTERM and waits `stopTimeout` (default 30 s, max 120 s) before SIGKILL; ALB deregistration runs in
parallel, so the app should keep serving for a few seconds after SIGTERM.

## Other platforms

- Azure Functions: no app-defined probes; the platform manages instances. Expose a lightweight HTTP function for
  external monitoring (Application Insights availability tests) rather than probes.
- Google Cloud Run: startup and liveness probes in the service YAML; no readiness probe (instances get traffic once
  started); SIGTERM gives 10 s before SIGKILL.
- Load balancers in front of VMs (Azure Load Balancer, Application Gateway, Front Door health probes): use `/readyz`,
  keep probe intervals and thresholds consistent across layers so the outer layer doesn't flap before the inner one.

## Gotchas

| Gotcha | Fix |
|--------|-----|
| Health endpoint behind auth middleware or IP allow-list | Exempt probe paths or allow platform sources |
| HTTPS redirect middleware answers probes with 301/308 | Exempt probe paths from redirects |
| Probes counted in request metrics and SLOs | Exclude by path or user agent |
| Same `/health` for liveness and readiness that checks the DB | Split into `/livez` and `/readyz` |
| Readiness checks the full dependency graph | Check only what this instance needs to serve |
