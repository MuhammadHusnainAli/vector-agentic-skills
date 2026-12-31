# Tooling and Configuration

## pyproject.toml essentials

```toml
[project]
name = "orders-api"
requires-python = ">=3.11"          # FastAPI dropped 3.10 in 0.162.6
dependencies = [
    "fastapi[standard]>=0.170.8",   # add ",mcp" for app.mcp()
    "pydantic-settings>=2.16",
    "sqlmodel>=0.0.67",
]

[dependency-groups]
dev = ["pytest>=8.4", "ruff>=0.14", "ty>=0.0.1"]

[tool.fastapi]
entrypoint = "app.main:app"         # used by `fastapi dev` / `fastapi run`

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "ASYNC", "S", "FAST"]
```

Ruff's `FAST` rules flag `Depends` used without `Annotated` (FAST002), a `response_model` that repeats the return
annotation (FAST001), and path parameters missing from the function signature (FAST003). `ASYNC` catches blocking
calls in `async def`. `S` covers bandit-style security checks.

With a `src/` layout, declare a build backend (hatchling in the generator) so `uv sync` installs the package and
`app.main:app` imports without `PYTHONPATH` tweaks.

## Commands

| Task | Command |
|------|---------|
| Create env + install | `uv sync` |
| Add a dependency | `uv add "fastapi[standard]"`, `uv add --dev pytest` |
| Dev server with reload | `uv run fastapi dev` (binds 127.0.0.1:8000, sets `FASTAPI_ENV=development`) |
| Production server | `fastapi run --port 8000` (binds 0.0.0.0) |
| Several processes on one host | `fastapi run --workers 4` (in containers, prefer 1 worker and more replicas) |
| Behind a proxy that strips a prefix | `fastapi run --root-path /api/v1` (`FastAPI(root_path=...)` is deprecated) |
| Lint / format / types | `uv run ruff check .`, `uv run ruff format .`, `uv run ty check` |
| Tests | `uv run pytest` |
| Export schema for SDKs | `uv run python -c "import json; from app.main import app; print(json.dumps(app.openapi()))" > openapi.json` |

`uvicorn app.main:app --host 0.0.0.0 --port 8080 --workers 4` becomes `fastapi run --port 8080 --workers 4`. Keep Uvicorn
directly only for Uvicorn-only options such as `--uds`.

## Settings with pydantic-settings

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="APP_", extra="ignore")

    environment: Literal["local", "test", "staging", "production"] = "local"
    database_url: SecretStr                      # required: startup fails fast if missing
    allowed_origins: list[str] = []              # APP_ALLOWED_ORIGINS='["https://app.example.com"]'

@lru_cache
def get_settings() -> Settings:
    return Settings()

SettingsDep = Annotated[Settings, Depends(get_settings)]
```

- Use `SecretStr` for secrets so they don't appear in logs or `repr`. Call `.get_secret_value()` at the point of use.
- `.env` is for local development only and stays out of git. Commit `.env.example`. In production, inject environment
  variables or mount secrets (Key Vault references, Kubernetes secrets).
- Tests: `app.dependency_overrides[get_settings] = lambda: Settings(environment="test", database_url="sqlite://")`.
  Code that calls `get_settings()` directly at import time (as `main.py` does for docs URLs) reads the environment, so
  set `APP_ENVIRONMENT=test` in the test runner too.
- A lifespan dependency may only depend on other lifespan dependencies. Use
  `Annotated[Settings, Depends(get_settings, scope="lifespan")]` inside `get_engine`.

## Dockerfile (uv)

```dockerfile
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project
COPY README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev
RUN useradd --uid 10001 --no-create-home appuser
USER appuser
ENV PATH="/app/.venv/bin:$PATH"
CMD ["fastapi", "run", "--port", "8000"]
```

- `pyproject.toml` must be in the working directory, because `fastapi run` reads `[tool.fastapi]` from it.
- Install dependencies before copying `src`, so code edits reuse the dependency layer.
- Use the exec form `CMD [...]` so the process receives SIGTERM and lifespan cleanup runs.
- Behind a TLS-terminating load balancer, add `--proxy-headers` and set `FORWARDED_ALLOW_IPS` to the proxy's addresses.

## CI pipeline (minimum)

```yaml
- uses: astral-sh/setup-uv@v7
- run: uv sync --locked
- run: uv run ruff check . && uv run ruff format --check .
- run: uv run ty check
- run: uv run pytest
- run: python skills/.../fastapi-api-designer/scripts/route_audit.py src   # optional design gate
```

Deployment targets: [azure-container-apps-deployer](../../../../cloud/azure/azure-container-apps-deployer/SKILL.md),
[azure-app-service-deployer](../../../../cloud/azure/azure-app-service-deployer/SKILL.md) and
[fastapi-deployment-observability](../../fastapi-deployment-observability/SKILL.md).
