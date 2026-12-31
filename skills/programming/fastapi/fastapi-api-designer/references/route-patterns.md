# Route Patterns (FastAPI 0.170+)

## A complete resource router

```python
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import OrderServiceDep


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sku: str = Field(min_length=1, max_length=40)
    quantity: int = Field(ge=1, le=1000)


class OrderUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quantity: int | None = Field(None, ge=1, le=1000)
    note: str | None = Field(None, max_length=500)


class OrderPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: str
    quantity: int
    note: str | None = None


class OrderFilters(BaseModel):
    limit: int = Field(20, ge=1, le=100)
    cursor: str | None = None
    sku: str | None = Field(None, max_length=40)


class OrderPage(BaseModel):
    items: list[OrderPublic]
    next_cursor: str | None


class ErrorBody(BaseModel):
    type: str
    title: str
    detail: str | None = None


OrderId = Annotated[int, Path(ge=1, description="Order identifier")]
router = APIRouter(prefix="/orders", tags=["orders"], responses={401: {"model": ErrorBody}})


@router.get("", operation_id="list_orders")
def list_orders(filters: Annotated[OrderFilters, Query()], service: OrderServiceDep) -> OrderPage:
    return service.list(filters)


@router.get("/{order_id}", operation_id="get_order", responses={404: {"model": ErrorBody}})
def get_order(order_id: OrderId, service: OrderServiceDep) -> OrderPublic:
    order = service.get(order_id)
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


@router.post("", status_code=status.HTTP_201_CREATED, operation_id="create_order")
def create_order(payload: OrderCreate, service: OrderServiceDep, response: Response) -> OrderPublic:
    order = service.create(payload)
    response.headers["Location"] = f"/v1/orders/{order.id}"
    return order


@router.patch("/{order_id}", operation_id="update_order", responses={404: {"model": ErrorBody}})
def update_order(order_id: OrderId, payload: OrderUpdate, service: OrderServiceDep) -> OrderPublic:
    # exclude_unset: fields the client omitted stay untouched; explicit null clears them
    changes = payload.model_dump(exclude_unset=True)
    order = service.update(order_id, changes)
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="delete_order")
def delete_order(order_id: OrderId, service: OrderServiceDep) -> None:
    service.delete(order_id)


@router.post("/{order_id}/cancel", operation_id="cancel_order")
def cancel_order(order_id: OrderId, service: OrderServiceDep) -> OrderPublic:
    """Actions that are not CRUD get a noun-like sub-resource with POST."""
    return service.cancel(order_id)
```

Mount it with `app.include_router(orders.router, prefix="/v1")`.

## Parameter models: what clients send

| Declaration | Client sends | Notes |
|-------------|--------------|-------|
| `filters: Annotated[OrderFilters, Query()]` | `?limit=20&sku=A1` | Flat fields, no `filters` key |
| `range: Annotated[DateRange \| None, Query()] = None` | Nothing, or both `start` and `end` | Sending one field requires the other |
| `headers: Annotated[TraceHeaders, Header()]` | `x-request-id: ...` | Field `x_request_id` maps to `x-request-id`; errors report the header name (0.152+) |
| `form: Annotated[SignupForm, Form()]` | form fields | Needs python-multipart (in `fastapi[standard]`) |
| `contact: Annotated[Person \| Company \| None, Form(discriminator="kind")] = None` | form fields with `kind` | Form model unions (0.161+) |

Behaviour to remember:
- `extra="forbid"` on one model rejects **every other field in the same location**, including individual
  parameters (0.160+). Use it on body models freely. On query models, use it only when the model owns the whole query
  string.
- Omitted parameters use defaults without validating them, unless `validate_default=True` (0.148+).
- JSON `null` is not "omitted" (0.151+): with `count: Annotated[int, Body(embed=True)] = 10`, `{}` gives 10 and
  `{"count": null}` is a 422.
- An empty browser form value counts as missing. Omitted booleans use their default, so give checkboxes a `= False`
  default (0.162+).

## Errors in one place

```python
class DomainError(Exception):
    status_code = 400
    type = "about:blank"
    title = "Bad request"

class OrderNotFound(DomainError):
    status_code, type, title = 404, "https://errors.example.com/order-not-found", "Order not found"

@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    body = ErrorBody(type=exc.type, title=exc.title, detail=str(exc) or None)
    return JSONResponse(body.model_dump(), status_code=exc.status_code, media_type="application/problem+json")
```

Services raise `OrderNotFound`, and routers stay free of HTTP error plumbing. The full problem-details design is in
[api-error-response-designer](../../../backend-apis/api-error-response-designer/SKILL.md).

## Pagination envelopes

- **Cursor** (recommended for feeds and large tables): `next_cursor` is an opaque, signed or base64 key of the last row
  (`created_at,id`). The query is `WHERE (created_at, id) < (:c, :i) ORDER BY created_at DESC, id DESC LIMIT :n+1`.
- **Offset** (admin tables): return `limit`, `offset` and an optional `total`. Cap `offset` or switch to cursors past
  about 10k rows.
- Always cap `limit` with `le=`, and keep `ORDER BY` deterministic (add the primary key).

## Uploads and limits

```python
app = FastAPI(max_body_size=1 * 1024 * 1024)                       # JSON APIs: 1 MiB
uploads = APIRouter(prefix="/files", tags=["files"], max_body_size=100 * 1024 * 1024)

@uploads.post("", status_code=201, operation_id="upload_file",
              form_limits={"max_files": 1, "max_fields": 5})
async def upload_file(file: UploadFile, title: Annotated[str, Form(max_length=200)]) -> FileInfo:
    ...
```

- `max_body_size` counts every byte read, including chunked bodies without `Content-Length`, and returns 413. A route's
  own setting beats its router's, which beats the app's.
- Middleware that reads the body before routing is limited by the **app** limit.
- `form_limits` caps the number of fields and files and the size of each text part (parser errors return 400).
  Per-file byte limits are your code's job.
- For large files, prefer direct-to-storage uploads with pre-signed URLs:
  [file-upload-api-designer](../../../backend-apis/file-upload-api-designer/SKILL.md).

## Status code cheat sheet

| Situation | Code | FastAPI |
|-----------|------|---------|
| Created | 201 | `status_code=status.HTTP_201_CREATED` + `Location` |
| Accepted for async work | 202 | return `{"status_url": ...}` |
| Deleted / no body | 204 | `status_code=204`, `-> None` |
| Validation error | 422 | automatic (`RequestValidationError`) |
| Wrong/missing JSON content type | 422/415 | `strict_content_type=True` by default since 0.132 |
| Conflict (unique key, version mismatch) | 409 | domain exception |
| Precondition failed (ETag) | 412 | compare `If-Match` |
| Body too large | 413 | automatic with `max_body_size` |
| Rate limited | 429 | `Retry-After` header |
