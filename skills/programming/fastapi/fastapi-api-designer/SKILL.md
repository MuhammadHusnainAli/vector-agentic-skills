---
name: fastapi-api-designer
description: "Design and review FastAPI endpoints on FastAPI 0.170+: one APIRouter per resource with prefix and tags, one function per HTTP operation, typed return annotations and response_model for filtering, Annotated parameters, Query/Header/Cookie/Form parameter models (optional groups, extra='forbid' effects), correct status codes, a consistent error model, pagination, versioning by router prefix, stable operation_id or generate_unique_id_function for clean generated SDKs, OpenAPI metadata and examples, automatic HEAD for GET routes, and request body limits with max_body_size and form_limits. Ships an AST route auditor that flags missing response types, multi-method handlers, verbs in paths, dict bodies, bodies on GET, unpaginated lists, old-style defaults, regex=, missing 201s, untagged routers and SDK-unfriendly operation IDs. Use when designing new FastAPI routes, reviewing an existing FastAPI API, preparing an API for SDK generation, or fixing OpenAPI output."
metadata:
  category: programming
  subcategory: fastapi
  version: "1.0.0"
---

# FastAPI API Designer

FastAPI generates the OpenAPI document from your Python signatures. Every design choice in a path operation function
ends up in the contract that clients, SDK generators and MCP tooling read. A `dict` body produces an empty schema. A
missing return type leaks internal fields. A function that serves `GET` and `PUT` gets one confusing operation ID, and
a Pydantic model on a `GET` silently becomes a request body. This skill designs endpoints whose signatures produce a
clean, stable contract, and audits existing routers for the patterns that don't.

## Trigger Conditions

Activate this skill when the user:
- Designs new FastAPI endpoints, routers or request/response models
- Reviews an existing FastAPI API or its `/docs` / `openapi.json` output
- Wants generated TypeScript/Python clients with readable method names
- Adds pagination, filtering, versioning, uploads or error responses to a FastAPI service

General REST rules: [rest-api-endpoint-designer](../../backend-apis/rest-api-endpoint-designer/SKILL.md),
[api-error-response-designer](../../backend-apis/api-error-response-designer/SKILL.md),
[api-pagination-designer](../../backend-apis/api-pagination-designer/SKILL.md),
[rest-api-versioning-strategist](../../backend-apis/rest-api-versioning-strategist/SKILL.md).

## Core Rules

1. **Router per resource.** `APIRouter(prefix="/orders", tags=["orders"], dependencies=[CurrentUserDep])`. Put
   options that belong to one inclusion (a second prefix, `max_body_size`) on `include_router()`.
2. **One HTTP operation per function.** Write separate `@router.get` and `@router.put` handlers and share the logic
   through a service or dependency. Never `api_route(methods=[...])` for CRUD.
3. **Declare the return type.** `-> OrderPublic` validates, filters, documents and serializes the result (in Rust,
   via Pydantic). Use `response_model=OrderPublic` only when you return a different type, such as an ORM row or
   `InternalOrder`. Don't build `JSONResponse(jsonable_encoder(...))` by hand. `ORJSONResponse` is deprecated.
4. **Annotated everywhere.** `limit: Annotated[int, Query(ge=1, le=100)] = 20`. Keep the default on the parameter and the
   constraints in the marker. Use `pattern=`, never `regex=`. Unknown keywords raise `TypeError` (0.155+).
5. **Parameter models for groups.** `page: Annotated[Pagination, Query()]`. A bare `page: Pagination` on a GET is a
   body. Use `Model | None = None` for all-or-none groups. With `extra="forbid"`, a model rejects **sibling** fields
   in the same location (0.160+), including other parameters' fields, so forbid extras only where nothing else shares
   that location.
6. **Separate input and output models.** `OrderCreate` (`extra="forbid"`), `OrderUpdate` (all optional, apply with
   `model_dump(exclude_unset=True)`), `OrderPublic` (`from_attributes=True`). Never return the table model if it holds
   internal columns.
7. **Status codes.** POST that creates returns `status_code=201`, ideally with a `Location` header. DELETE returns
   `204` and `-> None`. Async accept returns `202` with a status URL. Validation errors stay `422`, unless your API
   standard maps them to `400` in one exception handler.
8. **Errors.** One error shape app-wide. Raise domain exceptions from services and map them to HTTP in exception
   handlers. Document them with `responses={404: {"model": ErrorBody}}`.
9. **Pagination on every list.** Use a `Pagination` or cursor model, and return an envelope (`items`, `next_cursor` or
   `limit`/`offset`/`total`) rather than a bare unbounded `list`.
10. **Stable operation IDs.** Set `operation_id="list_orders"` per route, or
    `FastAPI(generate_unique_id_function=lambda r: f"{r.tags[0]}-{r.name}")`. SDK method names and MCP tool names come
    from these.
11. **Versioning.** Prefix routers (`include_router(v1_orders.router, prefix="/v1")`). Run v2 alongside v1 and diff the
    contracts in CI.
12. **Body limits.** `FastAPI(max_body_size=1 * 1024 * 1024)`. Raise it per upload router or operation, and use
    `form_limits={"max_fields": ..., "max_files": ..., "max_part_size": ...}` for multipart. Oversized bodies get 413.
13. **HEAD comes free.** Since 0.170, every GET route answers HEAD automatically. Don't add hand-written HEAD
    handlers.

## Workflow

```
1. RESOURCES -> nouns, URLs, which operations each needs (list/get/create/update/delete/actions)
2. MODELS    -> XCreate / XUpdate / XPublic, parameter models (Pagination, filters), ErrorBody
3. ROUTES    -> one function each: method, path, status_code, return type, operation_id, responses=
4. LIMITS    -> max_body_size / form_limits, pagination caps (le=100), string max_length
5. AUDIT     -> python scripts/route_audit.py src/app ; fix medium findings
6. CONTRACT  -> export app.openapi(); lint (openapi-spec-writer); diff against main (openapi_compare.py)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FAD001 | medium | No return annotation or `response_model` |
| FAD002 | medium | One function handles several HTTP methods |
| FAD003 | medium | Verb in the path |
| FAD004 | medium | Body typed as `dict`/`Any` |
| FAD005 | medium | Pydantic model on GET/HEAD/DELETE without `Query()`, so it becomes a body |
| FAD006 | medium | GET returning `list[...]` with no pagination parameters |
| FAD007 | medium | FastAPI marker as default value instead of `Annotated` |
| FAD008 | medium | `regex=` instead of `pattern=` |
| FAD009 | low | Create-style POST without `status_code=201` |
| FAD010 | low | `APIRouter` without `tags` |
| FAD011 | low | Path parameter not snake_case |
| FAD012 | low | No `operation_id` and no `generate_unique_id_function` |

## Output

For design: the route table (method, path, function, status, request model, response model, operation_id), the model
definitions and router code. For review: findings by code with the corrected signature for each, then the contract
diff if paths or schemas change.

## Scripts

`scripts/route_audit.py` parses the code without importing it, so it runs in CI with no dependencies installed.
It shares model and alias definitions across all scanned files, which means schemas in another module are recognised.

```bash
python scripts/route_audit.py src/app                    # all routers, recursive
python scripts/route_audit.py src/app/api/routers/orders.py --json
python scripts/route_audit.py src --min-severity medium  # CI gate: exit 1 on medium/high
```

## Additional Resources

| File | Content |
|------|---------|
| [route-patterns.md](references/route-patterns.md) | Complete CRUD router, parameter models, partial updates, errors, pagination envelopes, uploads and limits |
| [openapi-and-sdks.md](references/openapi-and-sdks.md) | operation IDs, tags, examples, responses=, separate input/output schemas, exporting and diffing the contract, SDK generation |

Related: [fastapi-project-scaffolder](../fastapi-project-scaffolder/SKILL.md),
[fastapi-dependency-injection-designer](../fastapi-dependency-injection-designer/SKILL.md),
[fastapi-code-enhancer](../fastapi-code-enhancer/SKILL.md),
[fastapi-security-hardener](../fastapi-security-hardener/SKILL.md),
[fastapi-streaming-realtime-builder](../fastapi-streaming-realtime-builder/SKILL.md),
[openapi-spec-writer](../../backend-apis/openapi-spec-writer/SKILL.md).
