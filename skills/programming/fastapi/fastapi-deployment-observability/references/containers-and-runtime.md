# Containers and Runtime for FastAPI

Layout assumed (as in [fastapi-project-scaffolder](../../fastapi-project-scaffolder/SKILL.md)): `src/app/main.py`
defines `app`, `pyproject.toml` has `[tool.fastapi] entrypoint = "app.main:app"`, and dependencies are locked in
`uv.lock`.

## Reference Dockerfile (uv, multi-stage, non-root)

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
# 1. dependencies only: cached until pyproject.toml or uv.lock changes
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
# 2. the project itself
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

FROM python:3.13-slim
RUN useradd --create-home --uid 10001 app
WORKDIR /app
COPY --from=builder --chown=app:app /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8000
CMD ["fastapi", "run", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
```

- Pin the uv image tag to the version your team uses, and the Python base to a minor version. Rebuild weekly for OS
  patches.
- `--forwarded-allow-ips "*"` is acceptable only when the container is reachable solely through your ingress (Container
  Apps, Kubernetes with a private cluster network). On a VM, list the proxy's address.
- With `fastapi run` and an exec-form `CMD`, the server is PID 1 and receives SIGTERM directly. If you need a shell
  wrapper for setup, end it with `exec fastapi run ...`.
- Workers: add `--workers 2` only when one replica has two or more vCPUs.

`.dockerignore`:

```
.git
.venv
__pycache__/
*.pyc
.env
.env.*
tests/
.pytest_cache/
.ruff_cache/
Dockerfile*
```

## Start commands

| Situation | Command |
|-----------|---------|
| Container behind an ingress | `fastapi run --port 8000 --proxy-headers --forwarded-allow-ips "*"` |
| VM behind nginx on the same host | `fastapi run --host 127.0.0.1 --port 8000 --workers 4 --proxy-headers --forwarded-allow-ips 127.0.0.1` |
| Proxy strips `/api` | add `--root-path /api` |
| App Service code deploy | Startup command: `fastapi run --port 8000 --workers 4 --proxy-headers` (App Service routes to `PORT`/`WEBSITES_PORT`) |
| Unix socket or a Uvicorn-only flag | keep `uvicorn app.main:app --uds /run/app.sock ...` |

Uvicorn options not exposed by the FastAPI CLI (`--timeout-graceful-shutdown`, `--limit-concurrency`) can be passed by
running Uvicorn directly with the same app import string.

## Health endpoints

```python
# src/app/api/routers/health.py
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text

router = APIRouter(prefix="/health", tags=["health"], include_in_schema=False)


@router.get("/live")
def live() -> dict[str, str]:
    return {"status": "pass"}                      # no dependency checks, ever


@router.get("/ready")
async def ready(response: Response, engine: EngineDep, state: AppStateDep) -> dict:
    checks = {}
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["database"] = "pass"
    except Exception:
        checks["database"] = "fail"
    if state.shutting_down:
        checks["shutdown"] = "fail"
    ok = all(v == "pass" for v in checks.values())
    response.status_code = status.HTTP_200_OK if ok else status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "pass" if ok else "fail", "checks": checks}
```

Exclude these routes from telemetry and access logs, keep each check under about one second with timeouts, and don't
require auth. Return no versions or hostnames.

## Graceful shutdown sequence

1. The platform sends SIGTERM, or first runs a preStop hook such as `sleep 5` so load balancers stop routing.
2. Uvicorn stops accepting connections and waits for in-flight requests. Lifespan cleanup runs after that and closes
   pools and clients.
3. The platform kills the process after the grace period. Set the grace period longer than your slowest request plus
   the preStop delay.

Long streams (SSE, WebSockets) don't end by themselves. Watch for shutdown in the generator, or tell clients to
reconnect with `retry:` and event IDs.

## Probe settings

Kubernetes:

```yaml
startupProbe:   { httpGet: { path: /health/live, port: 8000 }, periodSeconds: 5, failureThreshold: 30 }   # up to 150 s to boot
livenessProbe:  { httpGet: { path: /health/live, port: 8000 }, periodSeconds: 10, timeoutSeconds: 2, failureThreshold: 3 }
readinessProbe: { httpGet: { path: /health/ready, port: 8000 }, periodSeconds: 5, timeoutSeconds: 2, failureThreshold: 2 }
lifecycle: { preStop: { exec: { command: ["sleep", "5"] } } }
terminationGracePeriodSeconds: 40
```

Azure Container Apps takes the same probe types in the container template (`probes:` with `type: Liveness|Readiness|Startup`).
App Service uses a single "Health check" path setting: point it at `/health/ready`. Lint probe configs with
[health-check-endpoint-designer](../../../backend-apis/health-check-endpoint-designer/SKILL.md).

## Settings module

```python
# src/app/core/config.py
from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", extra="ignore")

    environment: str = "local"
    database_url: SecretStr
    cors_origins: list[str] = []
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

Inject it with `SettingsDep = Annotated[Settings, Depends(get_settings, scope="lifespan")]`, and override it in tests
with `app.dependency_overrides[get_settings]`.
