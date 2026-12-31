# Routes and Transports

Three ways to put an MCP server in a FastAPI app, with what each one owns. Versions: FastAPI 0.170, fastmcp 4.2,
mcp 2.4 (protocol 2026-07-28).

## Route A: `app.mcp()` (FastAPI 0.169+)

```bash
uv add "fastapi[standard,mcp]"
```

```python
# src/app/main.py
from fastapi import FastAPI

from app.api.routers import items

app = FastAPI(title="Store API", version="1.4.0")
app.include_router(items.router)
mcp = app.mcp()            # FastMCP server at /mcp; app.mcp("/assistant") for another path

from app import mcp_tools  # noqa: E402,F401  registers @mcp.tool functions (import after mcp exists)
```

```python
# src/app/mcp_tools.py
from fastmcp.exceptions import ToolError

from app.main import mcp
from app.services import orders


@mcp.tool(annotations={"readOnlyHint": True})
def find_order(order_id: str) -> orders.OrderSummary:
    """Look up one order by its ID (format 'ord_' + 12 characters) and return status, total and items."""
    order = orders.get(order_id)
    if order is None:
        raise ToolError(f"No order with ID {order_id}")
    return order
```

What FastAPI does for you (from `fastapi/_mcp.py`):

- Builds `FastMCP(name=app.title, version=app.version, mask_error_details=True, **kwargs)`.
- Calls `server.http_app(path=..., stateless_http=True, host_origin_protection=True, allowed_hosts=...)`.
- Adds the MCP routes directly to the app's router (not as a mount), so your FastAPI middleware sees them, and
  `request.app` stays the FastAPI app.
- Merges the MCP lifespan into the app's lifespan.
- Adds the hostname from `FASTAPI_PUBLIC_URL` to the allowed hosts (plus `FASTMCP_HTTP_ALLOWED_HOSTS`).
- Raises `ValueError` if an MCP route path collides with an existing route.

Consequences:

- `@mcp.custom_route()` added **after** `app.mcp()` is not served. Use `@app.get("/health")`.
- `auth` must be passed to `app.mcp(auth=...)`. Assigning `mcp.auth` later raises `RuntimeError` at startup.
- Stateless: no `Mcp-Session-Id`, any worker can serve any request, no sticky sessions needed. Features that need a
  server-to-client back-channel on legacy protocol versions (sampling, push elicitation) are not available; use
  route B with stateful sessions if you need them.

## Route B: Mount a standalone FastMCP server

```python
# src/app/mcp_server.py
from fastmcp import FastMCP

mcp = FastMCP("Store Tools", mask_error_details=True)


@mcp.tool
def check_stock(sku: str) -> int:
    """Return units in stock for a SKU."""
    ...
```

```python
# src/app/main.py
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastmcp.utilities.lifespan import combine_lifespans

from app.mcp_server import mcp


@asynccontextmanager
async def app_lifespan(app: FastAPI):
    yield


mcp_app = mcp.http_app(path="/mcp")                  # stateful by default; stateless_http=True to drop sessions
app = FastAPI(lifespan=combine_lifespans(app_lifespan, mcp_app.lifespan))


@app.get("/status")
def status() -> dict[str, str]:
    return {"status": "ok"}


app.mount("/", mcp_app)                              # after every route and router
```

- Lifespans start in the order given and stop in reverse.
- Mount the app object, never `app.routes.extend(mcp_app.routes)`: the routes alone lose the auth and Host-check
  middleware, so valid tokens are rejected and the Host check never runs.
- Mounting at `/` keeps OAuth discovery documents (`/.well-known/...`) at the root, where clients look for them.
- Stateful sessions keep an `Mcp-Session-Id` in one worker's memory: use one worker, or sticky sessions on the load
  balancer, or `stateless_http=True`.

## Route C: Official MCP SDK v2 (`mcp` package)

v2 renamed the high-level server class: `from mcp.server import MCPServer` (the v1 `mcp.server.fastmcp.FastMCP` is
deprecated). Decorators take parentheses: `@mcp.tool()`.

```python
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

notes = MCPServer("Notes")
tasks = MCPServer("Tasks")

security = TransportSecuritySettings(
    allowed_hosts=["api.example.com", "api.example.com:*"],
    allowed_origins=["https://app.example.com"],
)
notes_app = notes.streamable_http_app(transport_security=security)   # builds notes.session_manager
tasks_app = tasks.streamable_http_app(transport_security=security)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(notes.session_manager.run())
        await stack.enter_async_context(tasks.session_manager.run())
        yield


app = FastAPI(lifespan=lifespan)
app.mount("/notes", notes_app)   # endpoint /notes/mcp
app.mount("/tasks", tasks_app)   # endpoint /tasks/mcp
```

- A mounted sub-application's lifespan never runs. Without `session_manager.run()` in the host lifespan the first
  request fails with `RuntimeError: Task group is not initialized. Make sure to use run().`
- `session_manager` exists only after `streamable_http_app()` is called: build the app at module level, touch the
  manager inside the lifespan.
- `streamable_http_path="/"` makes the mount prefix the whole endpoint (`/notes/` instead of `/notes/mcp`).
- `@mcp.custom_route("/health", methods=["GET"])` adds plain HTTP endpoints that are **never authenticated**.
- `mcp.sse_app()` exists for the superseded SSE transport; do not use it for new servers.

### Host and Origin checks

| Response | Meaning | Fix |
|----------|---------|-----|
| `421 Misdirected Request` "Invalid Host header" | Host not in `allowed_hosts` (default: localhost only) | List the public host and `host:*` |
| `403 Forbidden` "Invalid Origin header" | Browser origin not in `allowed_origins` | List each web origin exactly |

Behind a proxy that already controls `Host`, use `validate_host=False` (Origin is still checked). Passing a
non-localhost `host=` does **not** allowlist it; it disables the localhost default and accepts every Host.

### Sessions and workers

| Client protocol | Session | Load balancer |
|-----------------|---------|---------------|
| 2026-07-28 | None (each POST is self-contained) | Any worker |
| 2025-11-25 and earlier (default) | `Mcp-Session-Id` in one worker's memory | Sticky sessions, else `404 Session not found` |
| 2025-11-25 and earlier with `stateless_http=True` | None | Any worker; loses server-to-client back-channel and resumability |

Multi-round-trip tools (and tools using `Resolve(...)` dependencies) seal `request_state` with a per-process random
key. With several workers, give every instance the same keys **and** the same server name or audience:

```python
from mcp.server.mcpserver import MCPServer, RequestStateSecurity

mcp = MCPServer(
    "billing",
    request_state_security=RequestStateSecurity(keys=[settings.mcp_state_key]),  # >= 32 bytes, from Key Vault
)
```

Generate the key once with `python -c "import secrets; print(secrets.token_hex(32))"`. Resource change notifications
across replicas need a shared `SubscriptionBus` implementation (Redis, NATS); the SDK ships only an in-memory bus.

## Behind a TLS-terminating proxy

Run the server with proxy headers so redirects keep `https://`:

```bash
fastapi run --proxy-headers --forwarded-allow-ips="10.0.0.0/8"
# or: uvicorn app.main:app --proxy-headers --forwarded-allow-ips="10.0.0.0/8"
```

Without it, a `/mcp` -> `/mcp/` redirect points at `http://` and the Python client refuses the downgrade. Configure
clients with the exact URL the server serves to avoid redirects altogether.

## Which route for which requirement

| Requirement | Route |
|-------------|-------|
| New app, tools next to endpoints, simplest auth | A |
| Several workers or serverless, no sticky sessions | A (stateless) or C with 2026-07-28 clients |
| Sampling / elicitation / server push to legacy clients | B (stateful) or C (default), single worker or sticky |
| MCP server shared as a package by several apps | B |
| Several MCP servers in one app | B or C (one mount and one lifespan entry per server) |
| Organisation mandates the official SDK | C |
| Azure Functions host | A or C inside `func.AsgiFunctionApp` (stateless only); see [azure-functions-app-developer](../../../../cloud/azure/azure-functions-app-developer/SKILL.md) |
