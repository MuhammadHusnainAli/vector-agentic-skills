# Safe Upgrade Procedure

## Version timeline that matters for upgrades

| Version | Change | Action |
|---------|--------|--------|
| 0.100 | Pydantic 2 support | Migrate models (Pydantic 1 removed later) |
| 0.106 / 0.110 / 0.118 | `yield` dependency exit timing; exceptions in `yield` deps must be re-raised | Add bare `raise` in `except` blocks; pass IDs to background tasks |
| 0.115 | Query/Header/Cookie parameter models | Group repeated parameters |
| 0.121 | `Depends(scope="function" \| "request")` | Release sessions early for long responses |
| 0.126 / 0.128 | Pydantic v1 dropped, then `pydantic.v1` models dropped | All models on Pydantic 2 |
| 0.129 | Python 3.9 dropped | Runtime 3.10+ (3.11+ from 0.162.6) |
| 0.130 | JSON responses serialized by Pydantic (Rust) | Remove manual encoders |
| 0.131 | `ORJSONResponse`/`UJSONResponse` deprecated | Return typed values |
| 0.132 | `strict_content_type` on by default | Decide for clients without JSON content type |
| 0.134 / 0.135 | JSON Lines via `yield`; native SSE (`EventSourceResponse`) | Replace hand-framed streams |
| 0.137 | `router.routes` is a tree | Use `iter_route_contexts()` |
| 0.138-0.141 | `app.frontend()` | Replace SPA mounts |
| 0.142 / 0.143 | Native OpenTelemetry; exporter auto-config opt-in | Remove instrumentors, set env var if needed |
| 0.145 / 0.146 | `openapi_prefix` removed; `root_path` parameter deprecated | `fastapi run --root-path` |
| 0.147-0.162 | Form handling: empty values missing, booleans default | Test browser forms |
| 0.148 | Omitted defaults not validated | `validate_default=True` where validators normalise |
| 0.151 | JSON `null` distinct from omitted | Clients omit keys for defaults |
| 0.155 | Unknown marker keywords raise `TypeError` | `json_schema_extra` |
| 0.160 | Parameter model `extra` applies to siblings | Review `extra="forbid"` on query models |
| 0.162.6 | Python 3.10 dropped (3.11+) | Upgrade runtime first |
| 0.163 | `Depends(max_concurrency=...)` | Replace hand-made semaphores |
| 0.164 / 0.165 | `max_body_size`, `form_limits` | Replace custom size middleware |
| 0.166-0.168 | Lifespan dependencies; `Annotated` in `dependencies=[]`; context-manager dependencies | Replace `on_event`/`app.state` |
| 0.168.5 | Routing 2x-9x faster for many routes | No change needed |
| 0.169 | `app.mcp()` (FastMCP) | See fastapi-mcp-server-builder |
| 0.170 | Automatic `HEAD` for `GET` | Remove hand-written HEAD routes |

## Step by step

1. **Freeze the baseline.** Lock the current versions (`uv lock`), run the full test suite, and export the contract:
   ```bash
   uv run python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=1, sort_keys=True))" > openapi.before.json
   ```
2. **Scan.** `python scripts/fastapi_modernize.py . > modernize.txt`. Group the findings by code. Count high ones first.
3. **Runtime first.** Move to Python 3.11+ in CI, the Dockerfile and `requires-python`. Run the tests on the *old*
   FastAPI with the new Python.
4. **Bump dependencies.** `uv add "fastapi[standard]>=0.170.8" "pydantic>=2.14" pydantic-settings`. Fix import-time
   failures (FCE003, FCE004) until the app imports.
5. **Mechanical rewrites.** FCE001/FCE002/FCE005 in their own commits. Reviewers can then skim them.
6. **Behaviour decisions.** Write down a decision for each behaviour change in the timeline that affects your clients.
   Restoring old behaviour is legitimate when clients can't change yet:
   ```python
   app = FastAPI(strict_content_type=False)                       # temporary, with a removal date
   limit: Annotated[int, Query(ge=1, validate_default=True)] = 20  # validators run on defaults again
   ```
7. **Structural changes.** Lifespan dependencies, auth libraries, streaming and the frontend, each with tests that
   exercise the failure paths (expired token, upstream error, client disconnect).
8. **Contract check.**
   ```bash
   uv run python -c "...same as above..." > openapi.after.json
   python scripts/openapi_compare.py openapi.before.json openapi.after.json
   ```
   Exit code 0 means no removed operations, no new required inputs and no removed or retyped response fields.
   Operation ID changes (OC002) break generated SDKs, so revert them or set `operation_id=` explicitly.
9. **Behavioural tests on top of the diff.** For each changed route, send omitted, `null`, empty-string and invalid
   inputs as well as a valid request, and compare the status codes with the old version (run both versions in CI if
   possible).
10. **Roll out.** Canary or blue/green. Watch 4xx rates per route, because new 422s mean a behaviour change slipped
    through.

## Common upgrade failures

| Symptom | Cause | Fix |
|---------|-------|-----|
| `TypeError: Query() got an unexpected keyword argument` | Extra keywords removed in 0.155 | `json_schema_extra={...}` |
| Fields suddenly required (422 "Field required") | Pydantic 2 `Optional` without default | Add `= None` |
| 422 for requests that used to work, `Content-Type` missing | `strict_content_type` | Fix clients or set `strict_content_type=False` |
| `{"x": null}` now 422 | 0.151 null handling | Clients omit the key, or make the type nullable |
| Script listing routes misses routers | `router.routes` tree | `iter_route_contexts()` |
| Errors swallowed, 500 without logs | `yield` dependency `except` without `raise` | Re-raise |
| Startup code no longer runs | Passing `lifespan=` disables `on_event` handlers | Move everything to lifespan dependencies |
| OTel spans disappeared | Exporter auto-config opt-in (0.143) | Keep your providers or set `FASTAPI_OTEL_AUTO_CONFIGURE=true` |
