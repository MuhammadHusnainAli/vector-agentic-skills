---
name: health-check-endpoint-designer
description: "Design health check endpoints and probe settings that keep traffic on healthy instances without turning a dependency outage into a restart storm: liveness vs readiness vs startup semantics (never dependencies in liveness), /livez and /readyz conventions, the IETF health check format (application/health+json, pass/warn/fail), dependency checks with timeouts, caching and degraded mode, graceful shutdown (fail readiness, preStop delay, drain, SIGTERM), and probe settings for Kubernetes, Azure Container Apps, App Service, AWS ALB and ECS, with FastAPI, Express, Go and Spring Boot examples. Ships probe_config_lint.py, which reviews Kubernetes and Container Apps YAML for missing readiness probes, dependency checks in liveness, shared endpoints, overlapping timeouts, hair-trigger restarts and missing startup probes. Use when adding health endpoints, configuring probes, debugging restart loops or 502s during deploys, or reviewing shutdown."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Health Check Endpoint Designer

Health checks decide two things: whether an instance gets traffic, and whether it gets killed. Mixing those up is how a
30-second database blip becomes a full outage. The liveness probe checks the database, the database is slow, every pod
fails liveness at once, Kubernetes restarts all of them, and the cold starts hammer the recovering database. The same
mistakes show up in the other direction: no readiness probe means traffic arrives before the app is warm and keeps
arriving during shutdown, so every deploy throws 502s. This skill designs the endpoints, what each one checks, the probe
timings, and the shutdown sequence that makes deploys invisible to clients.

## Trigger Conditions

Activate this skill when the user:
- Adds `/health`, `/healthz`, `/livez`, `/readyz` or Actuator health endpoints
- Configures Kubernetes, Container Apps, App Service, ALB or ECS health checks
- Sees restart loops (CrashLoopBackOff), pods killed under load, or 502/503 errors during deploys and scale-in
- Implements graceful shutdown or connection draining

Container Apps and App Service settings: [azure-container-apps-deployer](../../../cloud/azure/azure-container-apps-deployer/SKILL.md),
[azure-app-service-deployer](../../../cloud/azure/azure-app-service-deployer/SKILL.md). FastAPI lifespan and shutdown:
[fastapi-deployment-observability](../../fastapi/fastapi-deployment-observability/SKILL.md). Alerting on health:
[opentelemetry-tracing-instrumenter](../opentelemetry-tracing-instrumenter/SKILL.md).

## Three Questions, Three Probes

| Probe | Question | On failure | May check | Must not check |
|-------|----------|-----------|-----------|----------------|
| Startup | Has the process finished starting? | Keep waiting, kill only after the startup budget | Same as liveness, plus one-time init done (migrations checked, model loaded) | Anything slow per call |
| Liveness | Is the process stuck beyond self-repair? | Restart the container | Event loop responsive, worker threads not deadlocked, process can serve a trivial request | Databases, caches, downstream APIs, disk of other services |
| Readiness | Should this instance get traffic right now? | Remove from load balancing (no restart) | Critical dependencies it can't serve without (cached), warm-up done, not shutting down, not overloaded | Optional dependencies (degrade instead) |

Rule of thumb: a restart must be able to fix whatever liveness detects. A down database is not fixed by restarting the API.

## Endpoint Conventions

| Path | Purpose | Notes |
|------|---------|-------|
| `/livez` | Liveness | Constant-time, no I/O, no auth, `200 {"status":"pass"}` |
| `/readyz` | Readiness | Cached dependency results (1-5 s), returns `503` when not ready or draining |
| `/healthz` | Legacy combined | Kubernetes itself deprecated `/healthz` in favour of `/livez` and `/readyz`; keep for old LBs only |
| `/health` (detailed) | Humans and dashboards | IETF format with per-check detail; authenticated or internal-only |
| `/actuator/health/liveness`, `/readiness` | Spring Boot | Enabled automatically on Kubernetes or with `management.endpoint.health.probes.enabled=true` |

## Response Format (IETF health check draft)

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/health+json
Cache-Control: no-store

{
  "status": "fail",
  "checks": {
    "postgres:responseTime": [{"componentType": "datastore", "observedValue": 2150,
                                "observedUnit": "ms", "status": "fail", "time": "2026-12-31T10:15:00Z",
                                "output": "timeout after 2000 ms"}],
    "redis:connections":     [{"componentType": "datastore", "status": "pass"}]
  }
}
```

`pass` -> 200, `warn` -> 200 (degraded but serving), `fail` -> 503. Public probes return only the status; keep versions,
hostnames and error strings for the authenticated detailed endpoint.

## Probe Timing

| Setting | Liveness | Readiness | Startup |
|---------|----------|-----------|---------|
| periodSeconds | 10 | 5 | 2-5 |
| timeoutSeconds | 1-2 (endpoint must answer in ms) | 2-3 | 1-2 |
| failureThreshold | 3-6 (30-60 s before restart) | 2-3 (quick removal) | budget / period (e.g. 30 x 5 s = 150 s) |
| initialDelaySeconds | 0 when a startup probe exists | 0 | 0 |

Always `timeoutSeconds < periodSeconds`. Use a startup probe instead of a long liveness `initialDelaySeconds`: the
startup budget only applies once, and liveness stays tight afterwards.

## Graceful Shutdown

```
SIGTERM received
 1. readiness -> 503 (draining=true); keep serving in-flight and new requests that still arrive
 2. wait for endpoint removal to propagate: preStop sleep 5-15 s (kube-proxy, ingress, LB deregistration)
 3. stop accepting new connections; finish in-flight requests (server graceful timeout, e.g. 20 s)
 4. close pools, flush telemetry, exit 0
terminationGracePeriodSeconds > preStop + drain timeout + flush (default 30 s is often too short)
```

## Workflow

```
1. CLASSIFY  -> which dependencies are critical (readiness) vs optional (degrade, warn)
2. ENDPOINTS -> /livez, /readyz, detailed /health (references/endpoint-implementations.md)
3. CHECKS    -> per-dependency timeouts (< probe timeout), background refresh or short cache, no thundering herd
4. PROBES    -> timings per platform (references/platform-probes.md)
5. LINT      -> python scripts/probe_config_lint.py k8s/deployment.yaml
6. SHUTDOWN  -> SIGTERM handler, readiness flip, preStop, drain timeout, grace period
7. VERIFY    -> kill a dependency: pods go unready, none restart; deploy under load: zero 5xx
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| HC001 | high | Liveness checks databases or downstream services (cascading restarts) |
| HC002 | high | No readiness probe or readiness always 200 (traffic during startup and shutdown) |
| HC003 | high | No graceful shutdown: SIGTERM kills in-flight requests; no preStop delay |
| HC004 | medium | Dependency checks without timeouts, or slower than the probe timeout |
| HC005 | medium | Every probe call fans out to all dependencies (thundering herd at scale); no caching |
| HC006 | medium | Long liveness `initialDelaySeconds` instead of a startup probe |
| HC007 | medium | Optional dependency failure marks the instance unready (should degrade with `warn`) |
| HC008 | low | Health endpoints leak versions, hostnames or stack traces publicly, or require auth the probe can't send |
| HC009 | low | Health endpoints logged and traced at full volume (noise and cost) |

## Output

Endpoint implementations for the stack, dependency classification, response format, probe configuration per platform,
shutdown sequence with timings, lint findings and a verification plan.

## Scripts

```bash
python scripts/probe_config_lint.py k8s/deployment.yaml
python scripts/probe_config_lint.py containerapp.yaml --json
```
Reads Kubernetes workloads (multi-document YAML) and Container Apps YAML (`probes` with `type: Liveness|Readiness|Startup`).
Codes HCK001-HCK008. Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable or unparsable YAML (anchors,
tags and flow mappings are not supported by its stdlib reader).

## Additional Resources

| File | Content |
|------|---------|
| [endpoint-implementations.md](references/endpoint-implementations.md) | FastAPI, Express, Go and Spring Boot endpoints with cached dependency checks, draining flag and SIGTERM handling |
| [platform-probes.md](references/platform-probes.md) | Kubernetes, Azure Container Apps, App Service health check, AWS ALB and ECS settings, defaults and gotchas |
