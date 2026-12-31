---
name: fastapi-project-scaffolder
description: "Start or restructure a FastAPI service on the current stack (FastAPI 0.170+, Pydantic 2.14, Python 3.11+): src/app layout with api/routers, schemas, services, repositories and core/config.py, pydantic-settings configuration with .env files, resources as lifespan dependencies instead of app.state, a module-level app, pyproject.toml with the [tool.fastapi] entrypoint for `fastapi dev` and `fastapi run`, uv dependency groups, Ruff with the FAST rules, ty, pytest with dependency overrides, an optional SQLModel data layer and an optional MCP server via app.mcp(), and a uv-based Dockerfile. Ships a generator that writes a tested project skeleton and never overwrites existing files. Use when creating a new FastAPI project, choosing a folder structure, setting up settings, tooling or Docker for FastAPI, or reorganising a single-file FastAPI app that has grown."
metadata:
  category: programming
  subcategory: fastapi
  version: "1.0.0"
---

# FastAPI Project Scaffolder

Most FastAPI projects start as one `main.py`. That works until the third router. Then settings get read in five places,
the database engine lives on `app.state`, tests patch globals, and `uvicorn main:app --reload` copied from a 2021 tutorial
is the only way to start the app. This skill sets up the layout and tooling the current FastAPI docs recommend. Resources
are lifespan dependencies, the entrypoint is declared once in `pyproject.toml`, and every layer can be tested through
`app.dependency_overrides`. The generator writes a project whose tests pass on FastAPI 0.170.8.

## Trigger Conditions

Activate this skill when the user:
- Starts a new FastAPI service, API or microservice, or asks "how should I structure my FastAPI project?"
- Has one large `main.py` and wants to split it into routers, schemas, services and repositories
- Sets up configuration (`BaseSettings`, `.env`), tooling (uv, Ruff, ty, pytest) or a Dockerfile for FastAPI
- Asks how to run FastAPI in development or production (`fastapi dev`, `fastapi run`, workers)

Existing code to modernise: [fastapi-code-enhancer](../fastapi-code-enhancer/SKILL.md). Endpoint design:
[fastapi-api-designer](../fastapi-api-designer/SKILL.md).

## The Layout

```
pyproject.toml              [tool.fastapi] entrypoint = "app.main:app", deps, Ruff, pytest
Dockerfile  .dockerignore  .env.example  .gitignore  README.md
src/app/
  main.py                   app = FastAPI(...); include_router(...); optional mcp = app.mcp()
  core/config.py            Settings(BaseSettings) + get_settings() + SettingsDep
  api/deps.py               shared Annotated aliases (ItemServiceDep, CurrentUserDep, ...)
  api/routers/<resource>.py one APIRouter per resource, one operation per function
  schemas/<resource>.py     Pydantic request/response models, parameter models
  services/<resource>.py    business rules, no FastAPI imports
  repositories/<resource>.py data access only
  db.py  models.py          engine (scope="lifespan"), session per request, table models
  mcp_server.py             MCP tools and auth (optional)
tests/
  conftest.py               TestClient fixture with dependency_overrides
  test_<resource>.py
```

Dependencies point one way: routers -> services -> repositories -> db. Schemas are shared. Only routers and `api/deps.py`
import FastAPI, so services and repositories can be reused from jobs, CLIs and MCP tools.

## Decisions

| Decision | Choose | Why |
|----------|--------|-----|
| App object | Module-level `app = FastAPI()` in `main.py` | Official guidance; the CLI and tests import it. Configure with dependencies, not a `create_app()` factory |
| Entrypoint | `[tool.fastapi] entrypoint = "app.main:app"` | `fastapi dev` and `fastapi run` find it without a file argument |
| Install | `fastapi[standard]` (`[standard,mcp]` for MCP) | Includes the CLI, Uvicorn, python-multipart, email validation, OTel auto-config support |
| Settings | `pydantic-settings` with `env_prefix`, cached `get_settings()` | One typed source, overridable in tests |
| Shared resources | `Depends(get_engine, scope="lifespan")` | Created once per worker, cleaned up at shutdown, injectable and overridable |
| Per-request resources | `yield` dependency (default `scope="request"`) | Cleanup runs after the response, so streaming still works |
| Startup hooks | Lifespan dependencies; never `@app.on_event` | `on_event` is deprecated |
| Sync vs async | `def` for blocking code, `async def` only when everything awaited is async | FastAPI runs `def` in a thread pool |
| Body limit | `FastAPI(max_body_size=...)`, larger per upload router | Unlimited by default |
| Docs in production | `docs_url=None` when `environment == "production"` | Keep `openapi.json` export in CI for SDKs |
| Tooling | uv, Ruff (`FAST`, `ASYNC`, `S`, `B`, `UP`), ty, pytest | Matches FastAPI's own recommendations |
| Container | `python:3.13-slim` + uv, `CMD ["fastapi", "run"]`, non-root user | One process per container; scale with replicas |

## Workflow

```
1. SHAPE     -> name, package (default "app"), data layer (sqlmodel | none), MCP (yes/no)
2. GENERATE  -> python scripts/scaffold_project.py <dir> [--db none] [--mcp]   (refuses non-empty dirs)
3. RUN       -> uv sync; cp .env.example .env; uv run fastapi dev; uv run pytest
4. EXTEND    -> per resource: schemas/x.py, repositories/x.py, services/x.py, api/routers/x.py, tests/test_x.py,
               then app.include_router(x.router, prefix="/v1")
5. CHECK     -> uv run ruff check . && uv run ty check; python ../fastapi-api-designer/scripts/route_audit.py src
6. SHIP      -> uv lock; docker build; see fastapi-deployment-observability for proxies, workers and OTel
```

To restructure an existing app, generate a skeleton next to it and move code layer by layer. Move the routers first,
then the settings, then the resources into lifespan dependencies. Keep the paths and response models identical, and
compare `app.openapi()` before and after with
[openapi_compare.py](../fastapi-code-enhancer/scripts/openapi_compare.py).

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FPS001 | high | Secrets or connection strings hard-coded in code instead of settings/env |
| FPS002 | high | Engine, client or model created at import time or stored on `app.state` instead of a lifespan dependency |
| FPS003 | medium | `@app.on_event("startup")`/`"shutdown"` (deprecated) |
| FPS004 | medium | Business logic inside path operation functions; services import FastAPI |
| FPS005 | medium | Start command `uvicorn main:app --reload` in production, or no `[tool.fastapi]` entrypoint |
| FPS006 | medium | No request body limit (`max_body_size`) on a public API |
| FPS007 | medium | Tests mutate globals instead of using `app.dependency_overrides` |
| FPS008 | low | `requirements.txt` without a lock file; no Ruff/type checker in CI |
| FPS009 | low | App factory used only to pass settings (prefer module-level app + dependencies) |

## Output

The generated tree or a target layout, the commands to run it, the next steps for adding resources, and any review findings
for an existing project. List the files with a one-line purpose each.

## Scripts

`scripts/scaffold_project.py` writes the project described above. Templates use FastAPI 0.170.8. Generated tests pass
with both `--db sqlmodel` and `--db none`, and with `--mcp`. It never overwrites files: an existing non-empty output
directory exits with code 2.

```bash
python scripts/scaffold_project.py my-service                     # SQLModel data layer
python scripts/scaffold_project.py my-service --db none --mcp     # in-memory repo + MCP server at /mcp
python scripts/scaffold_project.py out --name billing-api --package billing --dry-run
python scripts/scaffold_project.py out --dry-run --json           # machine-readable file list
```

## Additional Resources

| File | Content |
|------|---------|
| [layout-and-layers.md](references/layout-and-layers.md) | What goes in each folder, dependency direction, adding a resource, splitting a monolith `main.py` |
| [tooling-and-config.md](references/tooling-and-config.md) | pyproject.toml, uv, Ruff FAST rules, ty, pydantic-settings and .env, FastAPI CLI, Dockerfile, CI |

Related: [fastapi-dependency-injection-designer](../fastapi-dependency-injection-designer/SKILL.md),
[fastapi-database-integrator](../fastapi-database-integrator/SKILL.md),
[fastapi-mcp-server-builder](../fastapi-mcp-server-builder/SKILL.md),
[fastapi-testing-strategist](../fastapi-testing-strategist/SKILL.md),
[fastapi-deployment-observability](../fastapi-deployment-observability/SKILL.md).
