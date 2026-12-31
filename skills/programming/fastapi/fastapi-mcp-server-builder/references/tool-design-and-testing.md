# Tool Design, Testing and Deployment

## Designing tools a model can use

A model chooses tools from their names, descriptions and JSON Schemas. Everything it knows comes from the docstring
and type hints.

```python
from typing import Annotated, Literal

from fastmcp.exceptions import ToolError
from pydantic import BaseModel, Field


class OrderSummary(BaseModel):
    order_id: str
    status: Literal["pending", "paid", "shipped", "refunded"]
    total_cents: int
    item_count: int


class OrderPage(BaseModel):
    orders: list[OrderSummary]
    next_cursor: str | None = Field(description="Pass to the next call to get more results; null when done")


@mcp.tool(annotations={"readOnlyHint": True})
def find_orders(
    customer_email: Annotated[str, Field(description="Exact customer email address")],
    status: Literal["pending", "paid", "shipped", "refunded"] | None = None,
    limit: Annotated[int, Field(ge=1, le=50)] = 20,
    cursor: str | None = None,
) -> OrderPage:
    """Find a customer's orders, newest first. Use before refund_order to get the order ID."""
    return orders_service.search(customer_email, status=status, limit=limit, cursor=cursor)
```

Guidelines:

- **Task-shaped, few tools.** Model accuracy drops as the tool list grows. Merge CRUD endpoints into the operations
  users ask for. Keep descriptions under ~1,000 characters.
- **Names**: `verb_object`, unique across all mounted servers (FastMCP can prefix mounted servers).
- **Arguments**: `Literal` for enumerations, `Field(ge=, le=, pattern=)` for limits, defaults for optional ones. No
  `**kwargs`, no `dict[str, Any]` unless the data really is free-form.
- **Returns**: Pydantic models or `TypedDict` produce `structuredContent` plus an output schema; return IDs the next
  tool needs.
- **Size**: paginate; truncate long text fields; return counts with "use cursor to see more".
- **Annotations**: `readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint` let clients ask for
  confirmation before destructive calls. They are hints, not security: still check scopes.
- **Errors**: `raise ToolError("...")` for expected failures (not found, invalid state). The model reads the message
  and can recover. Unexpected exceptions are masked with `mask_error_details=True`.
- **Sync vs async**: `def` tools run in a worker thread; use `async def` only when every call inside is async.
- **Idempotency**: write tools accept an `idempotency_key` or are naturally idempotent, because clients retry.

### Resources and prompts

```python
@mcp.resource("catalog://categories")
def categories() -> list[str]:
    """All product categories."""
    return catalog.categories()


@mcp.resource("catalog://products/{sku}")
def product(sku: str) -> Product:
    """One product by SKU."""
    return catalog.get(sku)


@mcp.prompt
def triage_ticket(ticket_text: str) -> str:
    """Prompt template for classifying a support ticket."""
    return f"Classify this ticket as billing, shipping or product, then draft a reply:\n\n{ticket_text}"
```

Resources are read by the application (often attached as context); tools are called by the model; prompts are
templates the user picks.

## Generating tools from endpoints (`from_fastapi`)

```python
from fastmcp import FastMCP
from fastmcp.server.providers.openapi import MCPType, RouteMap

from app.main import app

generated = FastMCP.from_fastapi(
    app,
    route_maps=[RouteMap(methods=["POST", "PUT", "PATCH", "DELETE"], mcp_type=MCPType.EXCLUDE)],
    httpx_client_kwargs={"headers": {"Authorization": f"Bearer {settings.readonly_api_token}"}},
    mask_error_details=True,
)
mcp = app.mcp()
mcp.mount(generated)
```

- Tool names come from `operation_id` (cut at the first `__`). Set explicit `operation_id`s on routes, or
  `generate_unique_id_function`, before generating.
- Generated tools call the API **without** the MCP caller's token. Every caller acts with the configured token's
  permissions, so use a read-only, least-privilege token and protect the MCP server with its own auth.
- `from_fastapi()` reads the routes once; call it after all routers are included.
- Use it to prototype. Replace with curated tools once you see which calls the model actually makes.

## Testing

### FastMCP through the whole FastAPI app (routes A and B)

```python
# tests/test_mcp.py
import httpx2
import pytest
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.utilities.asgi_transport import StreamingASGITransport, run_asgi_lifespan

from app.main import app

pytestmark = pytest.mark.anyio


def http_client_factory(**kwargs):
    return httpx2.AsyncClient(transport=StreamingASGITransport(app), **kwargs)


async def test_check_stock_tool():
    transport = StreamableHttpTransport(
        "http://localhost/mcp",
        httpx_client_factory=http_client_factory,
        headers={"Authorization": "Bearer test-token"},   # with StaticTokenVerifier overridden in tests
    )
    async with run_asgi_lifespan(app), Client(transport) as client:
        tools = {t.name for t in await client.list_tools()}
        assert "check_stock" in tools
        result = await client.call_tool("check_stock", {"sku": "LAP-15-SLV"})
    assert result.data == 5


async def test_rejects_missing_token():
    transport = StreamableHttpTransport("http://localhost/mcp", httpx_client_factory=http_client_factory)
    with pytest.raises(Exception):
        async with run_asgi_lifespan(app), Client(transport) as client:
            await client.list_tools()
```

Fast unit tests can skip HTTP: `async with Client(mcp) as client` connects in memory (no auth, no middleware).

### Official SDK (route C)

```python
import pytest
from mcp import Client

from app.mcp_server import mcp

pytestmark = pytest.mark.anyio


async def test_add_note():
    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.call_tool("add_note", {"text": "ship it"})
    assert result.structured_content == {"result": "Saved: ship it"}
```

Tool exceptions come back as results with `is_error=True`, not raised exceptions; assert on that.

### Manual checks

```bash
fastapi dev                                                    # serve the app
fastmcp list http://127.0.0.1:8000/mcp                         # list tools and signatures
fastmcp call http://127.0.0.1:8000/mcp check_stock sku=LAP-15-SLV
npx @modelcontextprotocol/inspector                            # GUI: connect via Streamable HTTP
uv run mcp dev src/app/mcp_server.py                           # SDK servers in the Inspector
```

## Client configuration

Claude Code:

```bash
claude mcp add --transport http store https://api.example.com/mcp
claude mcp add --transport http store https://api.example.com/mcp --header "Authorization: Bearer $TOKEN"
```

JSON config used by Claude Desktop, Cursor and VS Code (field names vary slightly by client):

```json
{
  "mcpServers": {
    "store": {
      "type": "http",
      "url": "https://api.example.com/mcp"
    }
  }
}
```

Clients that support MCP OAuth discover the authorization server from the 401 + Protected Resource Metadata and
sign the user in; no token in the config.

## Deployment notes

- Same process as the REST API: `fastapi run --workers N` (route A is stateless, so N > 1 is fine).
- Set `FASTAPI_PUBLIC_URL` (route A) or `allowed_hosts` (routes B/C) to the public hostname.
- Behind TLS termination: `--proxy-headers --forwarded-allow-ips=...`.
- Streamable HTTP responses can stream; disable proxy buffering for `/mcp` and raise idle timeouts above your longest
  tool call.
- Health checks: a plain `@app.get("/healthz")`, not an MCP call.
- Container and Azure targets: [fastapi-deployment-observability](../../fastapi-deployment-observability/SKILL.md),
  [azure-container-apps-deployer](../../../../cloud/azure/azure-container-apps-deployer/SKILL.md).
- Observability: FastAPI's native OpenTelemetry covers route A requests; add the tool name as a span attribute in
  long-running tools.
