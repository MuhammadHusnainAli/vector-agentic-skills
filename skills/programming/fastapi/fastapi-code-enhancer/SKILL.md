---
name: fastapi-code-enhancer
description: "Modernise existing FastAPI code to the current release (FastAPI 0.170, Pydantic 2.14, Python 3.11+) without breaking clients: markers into Annotated, regex= to pattern=, extra Query keywords to json_schema_extra, Pydantic v1 to v2 and pydantic-settings, on_event and app.state to lifespan dependencies, python-jose to PyJWT, passlib to pwdlib, httpx to httpx2, deprecated ORJSONResponse and hand-built JSONResponse to typed returns, hand-framed SSE/NDJSON to EventSourceResponse and yield, uvicorn commands to fastapi run with [tool.fastapi], root_path to --root-path, SPA mounts to app.frontend(), instrumentors to native OpenTelemetry, blocking calls out of async def, while preserving changed behaviour (strict content type, null vs omitted, forms). Ships a scanner that prints exact rewrites and an OpenAPI before/after comparator. Use when upgrading FastAPI, cleaning up legacy or tutorial-era FastAPI code, or refactoring a FastAPI service safely."
metadata:
  category: programming
  subcategory: fastapi
  version: "1.0.0"
---

# FastAPI Code Enhancer

Most FastAPI code in the wild was written against 0.6x-0.10x tutorials. It has `Query(...)` defaults, Pydantic 1 models,
`@app.on_event`, `python-jose`, `ORJSONResponse` and a `uvicorn main:app --reload` start command. Between 0.115 and
0.170, FastAPI removed or deprecated much of that. It now requires Python 3.11+, rejects unknown `Query()` keywords,
treats JSON `null` differently from an omitted field, checks JSON `Content-Type` by default, and replaces startup hooks
with lifespan dependencies. This skill upgrades a codebase in safe, reviewable steps. It finds every legacy pattern
with its exact rewrite and proves with an OpenAPI diff that clients see the same contract afterwards.

## Trigger Conditions

Activate this skill when the user:
- Upgrades FastAPI, Pydantic or Starlette, or sees `TypeError` from `Query()`, `DeprecationWarning`s or Pydantic v1 errors
- Asks to "clean up", "modernise", "refactor" or "improve" an existing FastAPI service
- Has code copied from older tutorials (python-jose, passlib, `on_event`, `orm_mode`, `ORJSONResponse`)
- Wants confidence that a refactor did not change the public API

New projects: [fastapi-project-scaffolder](../fastapi-project-scaffolder/SKILL.md). Design-level review:
[fastapi-api-designer](../fastapi-api-designer/SKILL.md).

## Migration Map

| Legacy | Modern | Code |
|--------|--------|------|
| `q: str = Query(..., min_length=1)` | `q: Annotated[str, Query(min_length=1)]` | FCE001 |
| `limit: int = Query(20, ge=1)` | `limit: Annotated[int, Query(ge=1)] = 20` | FCE001 |
| `user: User = Depends(get_user)` | `UserDep = Annotated[User, Depends(get_user)]`; `user: UserDep` | FCE001 |
| `regex="^a"` | `pattern="^a"` | FCE002 |
| `Query(custom="x")` | `Query(json_schema_extra={"custom": "x"})` (unknown keywords raise `TypeError` since 0.155) | FCE003 |
| `from pydantic import BaseSettings` | `from pydantic_settings import BaseSettings, SettingsConfigDict` | FCE004 |
| `pydantic.v1` models | Pydantic 2 models (FastAPI dropped `pydantic.v1` support) | FCE004 |
| `class Config: orm_mode = True` | `model_config = ConfigDict(from_attributes=True)` | FCE005 |
| `.dict(exclude_unset=True)`, `.parse_obj()`, `.from_orm()` | `.model_dump(exclude_unset=True)`, `.model_validate()` | FCE005 |
| `@validator` / `@root_validator` | `@field_validator` / `@model_validator(mode=...)` | FCE005 |
| `@app.on_event("startup")` + `app.state.x` | `Depends(get_x, scope="lifespan")` alias | FCE006/007 |
| `from jose import jwt` | `import jwt` (PyJWT), catch `jwt.InvalidTokenError` | FCE008 |
| `passlib.CryptContext` | `pwdlib.PasswordHash.recommended()` (Argon2), keep verifying old hashes | FCE009 |
| `httpx` | `httpx2` (optional; FastAPI docs default) | FCE010 |
| `ORJSONResponse` / `UJSONResponse` | Return the typed value (Pydantic serializes in Rust) | FCE011 |
| `JSONResponse(jsonable_encoder(x))` | `return x` with a return type | FCE012 |
| `StreamingResponse(..., "text/event-stream")` | `response_class=EventSourceResponse`, `yield` items | FCE013 |
| `FastAPI(root_path="/api")` / `openapi_prefix` | `fastapi run --root-path /api` | FCE014 |
| `StaticFiles(html=True)` SPA / index.html catch-all | `app.frontend("/", directory="dist")` | FCE015 |
| `FastAPIInstrumentor.instrument_app(app)` | Native OpenTelemetry (`FastAPI(telemetry=...)`) | FCE016 |
| `for r in app.routes` | `iter_route_contexts(app.routes)` (routes are a tree since 0.137) | FCE017 |
| `time.sleep` / `requests` in `async def` | Async client, `def`, or `await asyncify(...)` | FCE018 |
| `uvicorn main:app --reload` | `[tool.fastapi] entrypoint`; `fastapi dev` / `fastapi run` | FCE019 |
| Python 3.9/3.10, `tiangolo/uvicorn-gunicorn-fastapi` | Python 3.11+ (`python:3.13-slim`), `CMD ["fastapi", "run"]` | FCE020 |

## Behaviour Changes to Preserve

These upgrades change runtime behaviour, not just syntax. Decide explicitly for each one:

- **0.132 strict JSON content type.** Requests without `Content-Type: application/json` are rejected. If old clients
  omit it, set `FastAPI(strict_content_type=False)` (also available on routers) and plan a deprecation.
- **0.148 defaults are not validated.** Omitted query, header, cookie and form defaults skip validators unless
  `validate_default=True`.
- **0.151 null is not omitted.** `{"count": null}` no longer means "use the default". It's validated as `None`.
- **0.147-0.162 forms.** Empty strings count as missing, and unselected file inputs count as missing. Omitted
  booleans use their declared default (give checkboxes `= False`).
- **0.160 parameter models.** `extra="forbid"` applies to sibling fields in the same location.
- **0.143 OpenTelemetry.** Exporter auto-configuration is opt-in (`FASTAPI_OTEL_AUTO_CONFIGURE=true`).
- **0.162.6 Python 3.11+.** Upgrade the runtime, base images and CI before upgrading FastAPI.

## Workflow

```
1. BASELINE  -> pin current versions; run tests; dump app.openapi() to openapi.before.json
2. SCAN      -> python scripts/fastapi_modernize.py .   (Python + Dockerfile + pyproject + scripts)
3. RUNTIME   -> Python 3.11+ first (FCE020), then fastapi[standard]>=0.170.8, pydantic>=2.14, pydantic-settings
4. FIX       -> one category per commit: FCE003/004 (break at import) -> FCE001/002 -> FCE005 -> FCE006/007
               -> auth libs (FCE008/009 with tests for old tokens and hashes) -> responses/streams -> startup commands
5. DECIDE    -> behaviour changes above: keep (document) or restore (strict_content_type=False, validate_default=True)
6. VERIFY    -> tests green; dump openapi.after.json;
               python scripts/openapi_compare.py openapi.before.json openapi.after.json  (must exit 0)
7. HARDEN    -> optional follow-ups: route_audit.py, dep_graph.py, security and performance skills
```

## Review Codes

FCE001-FCE021 as listed in the migration map, plus OC001-OC009 for contract changes. Severity follows impact: **high**
breaks at import or startup, or blocks the event loop (FCE003, FCE004, FCE014 `openapi_prefix`, FCE018, OC001, OC003-OC006).
**Medium** is deprecated or behaviour-relevant. **Low** is recommended but optional (httpx2, frontend, OTel, entrypoint).

## Output

A prioritised upgrade plan (runtime, then breaking imports, then syntax, then behaviour, then tooling), the concrete diffs
per finding, the behaviour decisions, and the OpenAPI comparison result. Never present an upgrade as done without the
comparison and a green test run.

## Scripts

```bash
python scripts/fastapi_modernize.py .                         # every .py, Dockerfile, pyproject.toml, *.sh, *.yml
python scripts/fastapi_modernize.py src/app pyproject.toml --json

python scripts/openapi_compare.py openapi.before.json openapi.after.json
python scripts/openapi_compare.py before.json after.json --fail-on high --json
```

`scripts/fastapi_modernize.py` prints every finding with the rewritten line (for example
`q: Annotated[str | None, Query(min_length=2, pattern='^[a-z]+$')] = None`). `scripts/openapi_compare.py` resolves `$ref`s
and Pydantic's nullable `anyOf`, and reports removed operations, changed operation IDs, new required parameters or
properties, type changes and removed response fields.

## Additional Resources

| File | Content |
|------|---------|
| [upgrade-recipes.md](references/upgrade-recipes.md) | Before/after code for every migration: Annotated, Pydantic 2, lifespan, PyJWT, pwdlib, httpx2, streaming, frontend, OTel, CLI |
| [safe-upgrade-procedure.md](references/safe-upgrade-procedure.md) | Version timeline 0.110-0.170, behaviour-change decisions, contract and test verification, rollout |

Related: [fastapi-dependency-injection-designer](../fastapi-dependency-injection-designer/SKILL.md),
[fastapi-security-hardener](../fastapi-security-hardener/SKILL.md),
[fastapi-streaming-realtime-builder](../fastapi-streaming-realtime-builder/SKILL.md),
[fastapi-performance-tuner](../fastapi-performance-tuner/SKILL.md),
[fastapi-deployment-observability](../fastapi-deployment-observability/SKILL.md),
[python-type-hints-annotator](../../python/python-type-hints-annotator/SKILL.md).
