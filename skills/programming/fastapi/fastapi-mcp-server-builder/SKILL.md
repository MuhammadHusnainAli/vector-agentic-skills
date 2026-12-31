---
name: fastapi-mcp-server-builder
description: "Build, secure, test and deploy Model Context Protocol (MCP) servers inside FastAPI apps on current releases (FastAPI 0.170, FastMCP 4.x, official MCP SDK v2). Picks between FastAPI's native app.mcp() (stateless Streamable HTTP at /mcp), mounting a standalone FastMCP server with http_app() and combined lifespans, and mounting the official SDK's MCPServer with streamable_http_app() and session_manager.run(). Covers authentication (JWTVerifier, introspection, Microsoft Entra AzureProvider, TokenVerifier plus AuthSettings with RFC 9728 metadata), the fact that FastAPI dependencies never protect MCP tools, sharing dependencies with FastMCP's Depends, Host and Origin allowlists (421/403), FastMCP.from_fastapi with route maps, tool design that LLMs use well, resources, prompts, ToolError, in-process tests, proxies and multi-worker deployment. Use when adding an MCP server to a FastAPI service, exposing API endpoints as MCP tools, securing or debugging a FastAPI MCP endpoint, or reviewing FastAPI MCP code."
metadata:
  category: programming
  subcategory: fastapi
  version: "1.0.0"
---

# FastAPI MCP Server Builder

An MCP server inside a FastAPI app is a second front door to the same code. It does not go through your API's
auth. FastAPI dependencies, including global ones set with `FastAPI(dependencies=[...])`, never run for MCP requests,
so an endpoint that requires login can sit next to a tool that anyone can call. The deployment also fails in its own
ways: a mounted MCP app whose lifespan never started fails on its first request, an unlisted public hostname gets
`421 Misdirected Request`, and auto-generated tools hand the model 80 endpoints with confusing names. This skill
picks the right integration route for the current releases, adds real authentication, designs tools a model can
use, and tests the whole thing in-process before it ships.

Versions assumed (Dec 2026): `fastapi` 0.170 (`app.mcp()` since 0.169.0), `fastmcp` 4.2, `mcp` (official SDK) 2.4,
protocol revision 2026-07-28, Python 3.11+.

## Trigger Conditions

Activate this skill when the user:
- Wants to add an MCP server, MCP tools, resources or prompts to a FastAPI app
- Asks to expose existing endpoints to Claude, ChatGPT, Cursor or another MCP client
- Uses `app.mcp()`, `FastMCP`, `fastmcp`, `MCPServer`, `streamable_http_app`, `http_app`, `from_fastapi` or `fastapi-mcp`
- Hits `421 Misdirected Request`, `Task group is not initialized`, `Session not found`, 401s from MCP clients or tools that ignore auth
- Needs MCP auth with Entra ID / Azure, Auth0, Keycloak or any JWT issuer
- Wants tests or a deployment plan for an MCP endpoint

API design for the HTTP side: [fastapi-api-designer](../fastapi-api-designer/SKILL.md). Security for the REST side:
[fastapi-security-hardener](../fastapi-security-hardener/SKILL.md). Deployment: [fastapi-deployment-observability](../fastapi-deployment-observability/SKILL.md).

## Choose the Route

| Route | Use when | Endpoint | Lifespan | Sessions |
|-------|----------|----------|----------|----------|
| **A. Native `app.mcp()`** (FastAPI 0.169+) | Default for new FastAPI apps | `/mcp` (or `app.mcp("/assistant")`) | FastAPI merges it for you | Stateless Streamable HTTP, any worker serves any request |
| **B. Mount a standalone FastMCP server** | Server is defined in its own module or package, or you need an `http_app()` option that `app.mcp()` does not expose (stateful sessions, custom middleware) | Mount prefix + `path` | You pass `mcp_app.lifespan` (or `combine_lifespans`) | Stateful by default; stateless with `stateless_http=True` |
| **C. Official MCP SDK `MCPServer` mounted** | Org standardises on the `mcp` package, needs SDK-only features (RequestStateSecurity, SubscriptionBus, low-level server) | Mount prefix + `/mcp` | You enter `mcp.session_manager.run()` in the FastAPI lifespan | Stateless for 2026-07-28 clients; legacy clients need sticky sessions or `stateless_http=True` |

Rules that hold on every route:
1. **FastAPI dependencies do not protect MCP tools.** Protect the MCP server with its own auth (`app.mcp(auth=...)`,
   `FastMCP(auth=...)`, or `MCPServer(token_verifier=..., auth=AuthSettings(...))`).
2. **Never accept identity as a tool argument.** A tool parameter declared with only FastAPI's `Depends()` raises
   `TypeError` at registration in FastMCP 4; on older versions it became a client-supplied argument. Read the caller
   from the verified token (`get_access_token()`).
3. **Allowlist the public host.** Native route: set `FASTAPI_PUBLIC_URL=https://api.example.com` (or
   `FASTMCP_HTTP_ALLOWED_HOSTS`). SDK route: `TransportSecuritySettings(allowed_hosts=[...], allowed_origins=[...])`.
   Missing host = `421`, untrusted browser origin = `403`.
4. **Mount at `/` last.** A `Mount("/")` matches every path; declare routes and routers first.

## Route A: Native `app.mcp()`

```python
# src/app/main.py
from typing import Annotated

from fastapi import Depends, FastAPI
from fastmcp.dependencies import Depends as MCPDepends
from fastmcp.server.auth.providers.jwt import JWTVerifier

from app.core.config import settings
from app.services.inventory import Inventory, get_inventory

app = FastAPI(title="Store API", version="1.4.0")
mcp = app.mcp(
    auth=JWTVerifier(
        jwks_uri=settings.jwks_uri,
        issuer=settings.jwt_issuer,
        audience=settings.mcp_audience,
    ),
)

InventoryDep = Annotated[Inventory, Depends(get_inventory), MCPDepends(get_inventory)]


@app.get("/items/{sku}/stock")
def read_stock(sku: str, inventory: InventoryDep) -> int:
    return inventory.units(sku)


@mcp.tool(annotations={"readOnlyHint": True})
def check_stock(sku: str, inventory: InventoryDep) -> int:
    """Return the number of units in stock for a product SKU such as 'LAP-15-SLV'."""
    return inventory.units(sku)
```

- Install `fastapi[standard,mcp]`. Run with `fastapi dev`; call with `fastmcp list http://127.0.0.1:8000/mcp`.
- `app.mcp()` passes extra arguments to `FastMCP(...)`, sets `name=app.title`, `version=app.version` and
  `mask_error_details=True` (unexpected exceptions reach the client as a generic error; raise `ToolError` for messages
  the model should read).
- FastAPI registers the MCP HTTP routes **when `app.mcp()` is called**. `@mcp.custom_route()` added later is not
  served; add extra HTTP routes with `@app.get()`.
- Pass `auth` to `app.mcp(auth=...)`; changing `mcp.auth` afterwards raises at startup.
- Add resources and prompts on the returned server (`@mcp.resource("stock://{sku}")`, `@mcp.prompt`).

## Route B: Mount a Standalone FastMCP Server

```python
from fastapi import FastAPI
from fastmcp.utilities.lifespan import combine_lifespans

from app.core.lifespan import app_lifespan
from app.mcp_server import mcp  # FastMCP("Store Tools", auth=...)

mcp_app = mcp.http_app(path="/mcp")
app = FastAPI(lifespan=combine_lifespans(app_lifespan, mcp_app.lifespan))

# ... include routers here ...

app.mount("/", mcp_app)  # last: matches every unmatched path, keeps OAuth discovery routes at the root
```

Mount `mcp_app` itself, never copy `mcp_app.routes` (you would drop its auth and Host-check middleware). Do not wrap
the whole FastAPI app in `CORSMiddleware` when FastMCP OAuth is enabled; FastMCP handles CORS for its OAuth routes,
so put browser-facing REST endpoints in a sub-app with its own CORS.

## Route C: Official MCP SDK v2

```python
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

mcp = MCPServer("Notes")


@mcp.tool()
def add_note(text: str) -> str:
    """Save a short note and return a confirmation."""
    return f"Saved: {text}"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with mcp.session_manager.run():  # forgetting this = "Task group is not initialized"
        yield


app = FastAPI(lifespan=lifespan)
security = TransportSecuritySettings(
    allowed_hosts=["api.example.com", "api.example.com:*"],
    allowed_origins=["https://app.example.com"],
)
app.mount("/", mcp.streamable_http_app(transport_security=security))
```

Auth on this route is `MCPServer(..., token_verifier=MyVerifier(), auth=AuthSettings(issuer_url=..., resource_server_url=..., required_scopes=[...], validate_token_resource=True))`.
The SDK publishes RFC 9728 metadata at `/.well-known/oauth-protected-resource/mcp` and answers unauthenticated calls
with `401` plus a `WWW-Authenticate` pointer. Details, multi-worker `RequestStateSecurity(keys=[...])` and the
legacy-session table: [routes-and-transports.md](references/routes-and-transports.md).

## Tool Design for Models

| Do | Avoid |
|----|-------|
| 5-15 task-shaped tools (`find_orders`, `refund_order`) | One tool per endpoint from `from_fastapi()` |
| Verb-object `snake_case` names, unique across mounted servers | `get_product_products__product_id__get` |
| A docstring that says what, when, and the format of each argument | Empty docstrings (the model sees nothing) |
| Typed parameters with `Annotated[..., Field(description=..., ge=1, le=100)]` | `dict`/`Any` parameters |
| Typed returns (Pydantic models, `TypedDict`) for structured output | Pre-formatted prose blobs |
| `limit`/`cursor` on list tools; cap result size | Returning 10,000 rows into the context window |
| `annotations={"readOnlyHint": True}` / `destructiveHint` / `idempotentHint` | Unmarked delete/refund tools |
| `raise ToolError("Order 123 is already refunded")` for expected failures | Leaking stack traces (keep `mask_error_details=True`) |
| Scope checks inside write tools | Trusting the client to only call read tools |

`FastMCP.from_fastapi(app, route_maps=[RouteMap(methods=["POST","PUT","PATCH","DELETE"], mcp_type=MCPType.EXCLUDE)])`
is fine for a quick read-only trial. For anything long-lived write curated tools. Generated tools call your API
**without** the MCP caller's token. More in [tool-design-and-testing.md](references/tool-design-and-testing.md).

## Workflow

```
1. ROUTE     -> pick A / B / C with the table above; record FastAPI, fastmcp and mcp versions in pyproject
2. TOOLS     -> list the user tasks, design 5-15 tools, typed params/returns, docstrings, annotations
3. SHARE     -> reuse service functions; share dependencies with Annotated[T, Depends(f), MCPDepends(f)]
4. AUTH      -> verifier/provider for the identity provider (JWT, introspection, Entra); scopes per write tool
5. HOSTS     -> FASTAPI_PUBLIC_URL or TransportSecuritySettings; proxy headers behind TLS termination
6. TEST      -> in-process client tests through the full app (auth + middleware), plus `fastmcp call` smoke test
7. AUDIT     -> python scripts/mcp_audit.py src/ ; fix every high/medium finding
8. DEPLOY    -> workers (stateless = no sticky sessions), health route, logs, client config snippet
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FMC001 | high | Tool parameter uses only FastAPI `Depends()`: FastMCP does not run it (error or client-supplied value) |
| FMC002 | medium | `app.mcp()` without `auth=`: every tool is public (low for a standalone `FastMCP()` / `MCPServer()`, which may be stdio-only) |
| FMC003 | high | `StaticTokenVerifier` outside tests: fixed tokens in production |
| FMC004 | high | MCP app mounted without its lifespan or `session_manager.run()`: first request fails |
| FMC005 | high | `app.mount("/", ...)` before routes are declared: later routes are unreachable |
| FMC006 | medium | Tool without a docstring: the model gets no description |
| FMC007 | medium | Tool parameter or return without a type hint: weak schema |
| FMC008 | medium | `from_fastapi()` without `route_maps`: write endpoints become tools |
| FMC009 | medium | `CORSMiddleware` on the whole app together with FastMCP auth: breaks OAuth discovery |
| FMC010 | high | `@mcp.custom_route()` registered after `app.mcp()`: never served |
| FMC011 | low | `streamable_http_app()` without `transport_security`: only localhost is accepted (421 in production) |
| FMC012 | medium | `print()` in a server that runs over stdio: corrupts the JSON-RPC stream (log to stderr) |

## Output

Route choice with reasons, the server module and FastAPI wiring, the tool list (names, parameters, return types,
annotations), auth configuration, host allowlist, tests, audit results and a client configuration snippet.

## Scripts

```bash
# Static audit of FastAPI + MCP code (AST, no imports executed)
python scripts/mcp_audit.py src/app/ [--json]

# Scaffold a runnable server + pytest file for one route and auth mode
python scripts/scaffold_mcp.py --mode native --auth jwt --out ./mcp-demo
python scripts/scaffold_mcp.py --mode sdk-mount --auth none --out ./sdk-demo
```

`scripts/mcp_audit.py` exits 1 on any high/medium finding and 2 on unreadable input. `scripts/scaffold_mcp.py`
refuses to overwrite existing files (exit 2).

## Additional Resources

| File | Content |
|------|---------|
| [routes-and-transports.md](references/routes-and-transports.md) | Full code for routes A/B/C, stateless vs legacy sessions, multi-worker keys, proxies, path changes, multiple servers |
| [auth-and-security.md](references/auth-and-security.md) | JWTVerifier, introspection, Entra AzureProvider, SDK TokenVerifier + AuthSettings, scopes per tool, host/origin checks |
| [tool-design-and-testing.md](references/tool-design-and-testing.md) | Tool, resource and prompt patterns, from_fastapi, errors, in-process tests, Inspector, client config, deployment |
