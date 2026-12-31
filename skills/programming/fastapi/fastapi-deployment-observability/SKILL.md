---
name: fastapi-deployment-observability
description: "Ship and operate FastAPI services on FastAPI 0.170+: production server with fastapi run (workers, --proxy-headers, --forwarded-allow-ips, --root-path; binds 0.0.0.0), [tool.fastapi] entrypoint, multi-stage Docker images with uv and a non-root user, health, readiness and startup probes, graceful shutdown, configuration and secrets with pydantic-settings, structured logging with request IDs, native OpenTelemetry traces, metrics and logs (0.142+; exporter auto-config is opt-in via FASTAPI_OTEL_AUTO_CONFIGURE since 0.143), Azure Monitor, FastAPI Cloud (fastapi deploy), and Azure Container Apps, App Service or Functions targets, plus FASTAPI_PUBLIC_URL for app.mcp(). Ships a Dockerfile linter for root containers, fastapi dev or --reload in images, baked-in secrets, unpinned bases, shell-form CMD, cache-busting COPY order, pip caches, missing proxy headers and port mismatches. Use when containerizing, deploying, configuring probes or adding logging, tracing and metrics to a FastAPI app."
metadata:
  category: programming
  subcategory: fastapi
  version: "1.0.0"
---

# FastAPI Deployment and Observability

A FastAPI app that works with `fastapi dev` can still fail in production. The container runs as root. A shell-form
`CMD` swallows SIGTERM, so in-flight requests are cut on every deploy. Behind the load balancer every client looks
like `10.0.0.4` on `http://`, so redirects and OAuth callbacks break. Nobody can tell which dependency made p99 jump.
This skill packages the app properly, wires probes and graceful shutdown, and turns on FastAPI's native OpenTelemetry
so every request is traced from the first deploy.

## Trigger Conditions

Activate this skill when the user:
- Writes or reviews a Dockerfile, compose file or startup command for FastAPI
- Deploys FastAPI to Kubernetes, Azure Container Apps, App Service, Azure Functions, FastAPI Cloud or a VM
- Adds health checks, logging, tracing, metrics or alerting to a FastAPI service
- Runs FastAPI behind a reverse proxy or path prefix, or exposes `app.mcp()` on a public host

Probe semantics: [health-check-endpoint-designer](../../backend-apis/health-check-endpoint-designer/SKILL.md).
Tracing in depth: [opentelemetry-tracing-instrumenter](../../backend-apis/opentelemetry-tracing-instrumenter/SKILL.md).
Azure targets: [azure-container-apps-deployer](../../../cloud/azure/azure-container-apps-deployer/SKILL.md),
[azure-app-service-deployer](../../../cloud/azure/azure-app-service-deployer/SKILL.md),
[azure-functions-app-developer](../../../cloud/azure/azure-functions-app-developer/SKILL.md),
[azure-monitor-observability](../../../cloud/azure/azure-monitor-observability/SKILL.md).

## Core Rules

1. **Start with the FastAPI CLI.** Declare `[tool.fastapi] entrypoint = "app.main:app"` in `pyproject.toml` and run
   `fastapi run`. It binds `0.0.0.0:8000` by default, unlike Uvicorn's loopback default. Keep `fastapi dev` and
   `--reload` out of images.
2. **Trust the proxy, and only the proxy.** `fastapi run --proxy-headers --forwarded-allow-ips <proxy CIDR or *
   inside a private network>`. For a stripped path prefix, use `--root-path /api` (the `FastAPI(root_path=)` argument
   is deprecated since 0.146).
3. **Workers vs replicas.** On VMs and App Service, run `--workers <vCPUs>`. On Kubernetes or Container Apps, run 1-2
   workers per replica and let the platform scale replicas. Sizing:
   [fastapi-performance-tuner](../fastapi-performance-tuner/SKILL.md).
4. **Build small, safe images.** Use multi-stage builds with uv and a locked `uv.lock`. Copy dependency files before
   source code. Use a slim pinned base (`python:3.13-slim`), a non-root `USER`, and an exec-form `CMD`. Never copy
   `.env` in. Lint it with `scripts/dockerfile_lint.py`.
5. **Three probes, three meanings.** Liveness (`/health/live`): the process can answer. It never checks dependencies.
   Readiness (`/health/ready`): it can serve traffic now (DB pool, required downstreams, warm caches). Startup: covers
   slow model loading so liveness doesn't kill a booting pod.
6. **Graceful shutdown.** SIGTERM must reach the server, which means an exec-form `CMD`. Readiness should fail first so
   no new traffic arrives. Lifespan dependencies close pools and clients on shutdown. Set the platform's grace period
   above your longest request (Kubernetes `terminationGracePeriodSeconds`).
7. **Configuration is environment.** One `Settings(BaseSettings)` class, provided as a lifespan dependency. Use
   `SecretStr` with no defaults for secrets. In Azure, use Key Vault references or managed identity. Fail fast at startup.
8. **Native OpenTelemetry first.** FastAPI 0.142+ emits HTTP server spans, metrics and logs with your existing
   providers. To let FastAPI configure OTLP exporters, install `fastapi[standard]` and set
   `FASTAPI_OTEL_AUTO_CONFIGURE=true`, `OTEL_SERVICE_NAME` and `OTEL_EXPORTER_OTLP_ENDPOINT` (opt-in since 0.143).
   Exclude health routes with `FastAPI(telemetry={"exclude": ...})`. Remove `FastAPIInstrumentor`/`opentelemetry-instrument`
   FastAPI instrumentation to avoid double spans. Keep DB and HTTP client instrumentation.
9. **Azure Monitor:** either point OTLP at a Collector that exports to Azure Monitor, or call
   `configure_azure_monitor()` from `azure-monitor-opentelemetry` and leave FastAPI's exporter auto-config off. Use
   one exporter path, never both.
10. **Structured logs with correlation.** Write JSON logs to stdout with `trace_id`/`span_id` (OpenTelemetry log
    correlation) and a request ID echoed in a response header. Never log tokens, cookies or full bodies.
11. **The four golden signals per route:** latency (p50/p95/p99), traffic, errors (5xx and unexpected 4xx) and
    saturation (CPU, pool waits, `max_concurrency` queueing). Alert on symptoms with SLO burn rates, not on every
    exception.
12. **Public MCP endpoints:** set `FASTAPI_PUBLIC_URL=https://api.example.com` so `app.mcp()` accepts the public
    `Host` header. FastAPI Cloud sets it for you. Otherwise clients get `421`
    ([fastapi-mcp-server-builder](../fastapi-mcp-server-builder/SKILL.md)).

## Deployment Targets

| Target | Command / artifact | Notes |
|--------|--------------------|-------|
| FastAPI Cloud | `fastapi deploy` | Official managed option. Sets `FASTAPI_PUBLIC_URL`, telemetry, HTTPS |
| Azure Container Apps | image in ACR, `az containerapp up/create` | Scale on HTTP concurrency. Probes in the template. Best fit for APIs and MCP servers |
| Azure App Service (Linux) | zip or container. Startup: `fastapi run --workers 4 --proxy-headers` or Gunicorn + `uvicorn.workers.UvicornWorker` | Slots for zero-downtime swaps. Health check path setting |
| Azure Functions | `func.AsgiFunctionApp(app=app, http_auth_level=...)` | Event-driven or spiky traffic. No long-lived connections (SSE/WebSockets) |
| Kubernetes | Deployment + Service + Ingress, HPA | 1-2 workers per pod. PodDisruptionBudget. preStop sleep for endpoint propagation |
| VM / bare metal | systemd unit running `fastapi run --workers N` behind nginx/Caddy | Proxy handles TLS and buffering (disable buffering for SSE) |

## Workflow

```
1. PACKAGE  -> pyproject [tool.fastapi], uv.lock, multi-stage Dockerfile (references/containers-and-runtime.md)
2. LINT     -> python scripts/dockerfile_lint.py Dockerfile [--platform-probes]
3. CONFIG   -> pydantic-settings, env per environment, secrets via Key Vault/managed identity
4. PROBES   -> /health/live, /health/ready (+ startup); graceful shutdown settings on the platform
5. OBSERVE  -> native OTel + exporters, JSON logs with trace IDs, dashboards for golden signals (references/observability.md)
6. DEPLOY   -> pick the target; CI builds once, promotes the same image digest through environments
7. VERIFY   -> smoke test through the public URL: /docs (if public), a real route, X-Forwarded headers, traces visible
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FDO001 | high | Container runs as root |
| FDO002 | high | `fastapi dev` or `--reload` in the image command |
| FDO003 | high | `.env`/keys copied into the image or secrets in `ENV`/`ARG` |
| FDO004 | medium | Base image unpinned or `:latest` |
| FDO005 | medium | Shell-form `CMD`/`ENTRYPOINT` (no graceful shutdown) |
| FDO006 | medium | `COPY . .` before dependency install |
| FDO007 | medium | pip cache left in the image |
| FDO008 | medium | No `--proxy-headers` |
| FDO009 | low | Build tools in a single-stage runtime image |
| FDO010 | low | `EXPOSE` doesn't match the server port |
| FDO011 | low | No `HEALTHCHECK` and no platform probes noted |
| FDO012 | medium | `apt-get install` without `--no-install-recommends` and list cleanup |

## Output

A Dockerfile and `.dockerignore`, the exact start command, probe and shutdown settings for the chosen platform, the
settings module, the telemetry setup (environment variables or code), and a post-deploy verification checklist. For
reviews, the linter findings with fixes.

## Scripts

```bash
python scripts/dockerfile_lint.py Dockerfile
python scripts/dockerfile_lint.py Dockerfile --platform-probes --json   # Kubernetes/Container Apps probe the app
```

## Additional Resources

| File | Content |
|------|---------|
| [containers-and-runtime.md](references/containers-and-runtime.md) | Reference Dockerfile with uv, .dockerignore, fastapi run flags, proxies and root path, health endpoints, graceful shutdown, Kubernetes and Container Apps probe settings, settings module |
| [observability.md](references/observability.md) | Native FastAPI OpenTelemetry, exporter auto-config, exclusions, Azure Monitor distro, Collector, JSON logging with trace correlation, request IDs, metrics, dashboards and SLO alerts |
