# OpenAPI Quality and SDK Generation

FastAPI emits OpenAPI 3.1 from your code. Generated clients, API portals, contract tests and tools such as
`FastMCP.from_fastapi()` consume that document, so its quality is part of the API.

## Operation IDs

Without configuration, FastAPI builds IDs like `read_order_v1_orders__order_id__get`. Generated SDKs turn those into
`readOrderV1OrdersOrderIdGet()`. Pick one of two fixes:

```python
# 1. Explicit per route (most control; also names MCP tools generated from the API)
@router.get("/{order_id}", operation_id="get_order")

# 2. Derived from tag + function name, app-wide
from fastapi.routing import APIRoute

def unique_id(route: APIRoute) -> str:
    return f"{route.tags[0]}-{route.name}" if route.tags else route.name

app = FastAPI(generate_unique_id_function=unique_id)
```

Treat operation IDs as part of the contract. Renaming one breaks generated SDK method names.

## Metadata that pays off

| Element | How | Why |
|---------|-----|-----|
| App info | `FastAPI(title=..., version=..., summary=..., contact=..., license_info=...)` | Portal and SDK package metadata |
| Tags | `APIRouter(tags=["orders"])` + `FastAPI(openapi_tags=[{"name": "orders", "description": ...}])` | Grouping, SDK service classes |
| Summaries | Docstring first line, or `summary=` | Readable docs |
| Field docs | `Field(description=..., examples=[...])` | Schema documentation |
| Request examples | `Body(openapi_examples={...})` | Several named examples in /docs |
| Error responses | `responses={404: {"model": ErrorBody}}` on the route or router | Typed errors in SDKs |
| Deprecation | `@router.get(..., deprecated=True)`, `Field(deprecated=True)` | Signals removal without breaking |
| External docs | `FastAPI(external_docs={"url": ..., "description": ...})` | Link to guides |
| Hide internals | `include_in_schema=False` | Health and debug routes |

## Input versus output schemas

With Pydantic 2, FastAPI generates separate `Model-Input` and `Model-Output` schemas when they differ (for example, a
field with a default is required in the output). This is correct, but some generators produce awkward names. If the
models really are symmetric, `FastAPI(separate_input_output_schemas=False)` merges them. The better fix is distinct
`XCreate` and `XPublic` models.

## Export, lint and diff in CI

```bash
uv run python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2, sort_keys=True))" > openapi.json
python ../openapi-spec-writer/scripts/openapi_lint.py openapi.json          # backend-apis skill
python ../../fastapi/fastapi-code-enhancer/scripts/openapi_compare.py openapi.main.json openapi.json
```

- Commit `openapi.json`, or build it in CI and compare it with the main branch's copy. A removed operation, a changed
  parameter type or a removed response field is a breaking change. Version it (new `/v2` router) instead.
- [openapi-spec-writer](../../../backend-apis/openapi-spec-writer/SKILL.md) lints the exported spec.
  [rest-api-versioning-strategist](../../../backend-apis/rest-api-versioning-strategist/SKILL.md) handles diff
  policy.

## SDK generation

The FastAPI agent guidance is to reuse the project's existing generator if it has one. For a new one, generate from
OpenAPI and regenerate whenever the schema changes, keeping edits in the generator inputs rather than the output.

| Target | Tool | Notes |
|--------|------|-------|
| TypeScript | `@hey-api/openapi-ts`, `openapi-typescript` + `openapi-fetch` | Use tags for service grouping |
| Python | `openapi-python-client` | Typed attrs/httpx client |
| Many languages | OpenAPI Generator | Configure `operationIdNameMapping` if IDs are poor |

Full pipeline: [sdk-from-openapi-generator](../../../backend-apis/sdk-from-openapi-generator/SKILL.md).

## Docs exposure

- Keep `/docs` off in production for internal APIs (`docs_url=None, redoc_url=None`), but keep `openapi_url` if a
  gateway or portal imports it. Otherwise set `openapi_url=None` and export the schema at build time.
- Behind a path-stripping proxy, start with `fastapi run --root-path /api` so `/api/docs` loads `/api/openapi.json`.
