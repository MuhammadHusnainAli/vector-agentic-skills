# Auth and Security for FastAPI MCP Servers

Over Streamable HTTP an MCP server is an OAuth 2.1 **resource server**: it verifies bearer tokens and never issues
them. Your identity provider (Entra ID, Auth0, Keycloak, Okta, Cognito) is the authorization server.

## The rule that causes most incidents

FastAPI dependencies, routers' `dependencies=[...]` and `FastAPI(dependencies=[...])` do **not** run for MCP
requests on any route (A, B or C). Middleware runs for route A (routes are added to the app router) but not as a
substitute for MCP auth: the MCP layer must still know who the caller is to do per-tool checks.

```python
# WRONG: the REST endpoint is protected, the tool is not
router = APIRouter(dependencies=[Depends(require_user)])

@mcp.tool
def delete_customer(customer_id: str) -> None: ...
```

## FastMCP providers (routes A and B)

| Provider | Import | Use for |
|----------|--------|---------|
| `JWTVerifier` | `fastmcp.server.auth.providers.jwt` | JWTs from any issuer with a JWKS endpoint (most common) |
| `IntrospectionTokenVerifier` | `fastmcp.server.auth.providers.introspection` | Opaque tokens, RFC 7662 introspection, instant revocation |
| `AzureProvider` | `fastmcp.server.auth.providers.azure` | Microsoft Entra ID with the full browser OAuth flow for MCP clients |
| `StaticTokenVerifier` | `fastmcp.server.auth.providers.jwt` | Local development and tests only |
| Remote OAuth / OAuth proxy / OIDC proxy | see FastMCP docs | Clients that need discovery + dynamic registration against IdPs that lack it |

### JWT (JWKS)

```python
from fastmcp.server.auth.providers.jwt import JWTVerifier

auth = JWTVerifier(
    jwks_uri="https://login.example.com/.well-known/jwks.json",
    issuer="https://login.example.com/",
    audience="api://store-mcp",          # reject tokens minted for other APIs
    required_scopes=["mcp.read"],
    # algorithm="ES256" or algorithms=["RS256", "ES256"] during a key migration
)
mcp = app.mcp(auth=auth)
```

### Opaque tokens (introspection)

```python
from fastmcp.server.auth.providers.introspection import IntrospectionTokenVerifier

auth = IntrospectionTokenVerifier(
    introspection_url="https://auth.example.com/oauth/introspect",
    client_id="store-mcp",
    client_secret=settings.introspection_secret.get_secret_value(),
    audience="store-mcp",
    cache_ttl_seconds=30,   # default: no cache (revocation is immediate)
)
```

### Microsoft Entra ID (Azure)

App registration: platform "Web" with redirect URI `https://<host>/auth/callback`; **Expose an API** with
Application ID URI `api://<client-id>` and scopes such as `read`, `write`.

```python
from fastmcp.server.auth.providers.azure import AzureProvider

auth = AzureProvider(
    client_id=settings.entra_client_id,
    client_secret=settings.entra_client_secret.get_secret_value(),   # Key Vault reference in Azure
    tenant_id=settings.entra_tenant_id,                              # required; "common" is not allowed for new apps
    base_url="https://api.example.com",                              # must match the redirect URI host
    required_scopes=["read"],                                        # unprefixed; FastMCP adds api://<client-id>/
    # additional_authorize_scopes=["User.Read"],                     # Graph scopes, sent as-is
)
mcp = app.mcp(auth=auth)
```

Tokens carry `oid`, `tid`, `preferred_username`; read them with `get_access_token().claims`. Store secrets in Key
Vault and reference them from app settings: [azure-identity-rbac-designer](../../../../cloud/azure/azure-identity-rbac-designer/SKILL.md).

## Official SDK (route C)

```python
from pydantic import AnyHttpUrl

from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings

RESOURCE = "https://api.example.com/mcp"


class JwksVerifier(TokenVerifier):
    async def verify_token(self, token: str) -> AccessToken | None:
        claims = await verify_jwt(token)          # PyJWT + PyJWKClient; return None on any failure
        if claims is None or claims.get("aud") != RESOURCE:
            return None
        return AccessToken(
            token=token,
            client_id=claims["azp"],
            scopes=claims.get("scp", "").split(),
            expires_at=claims["exp"],
            resource=RESOURCE,
        )


mcp = MCPServer(
    "Store",
    token_verifier=JwksVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl("https://login.example.com/"),
        resource_server_url=AnyHttpUrl(RESOURCE),
        required_scopes=["mcp.read"],
        validate_token_resource=True,
    ),
)
```

- `token_verifier=` and `auth=` must be passed together (otherwise `ValueError`).
- The SDK serves RFC 9728 Protected Resource Metadata at `/.well-known/oauth-protected-resource/mcp` and answers a
  missing or invalid token with `401` + `WWW-Authenticate: Bearer resource_metadata="..."`; a token without a
  required scope gets `403` with `scope="..."`.
- `validate_token_resource=True` when your IdP binds tokens to the requested `resource`; with Entra or Auth0 audience
  identifiers leave it off and check `aud` in the verifier.
- `scopes_supported` advertises optional scopes; check them yourself in write tools.
- `auth_server_provider=` (embedded authorization server) is legacy; do not use it for new servers.
- stdio servers and the in-memory test `Client(mcp)` never see auth.

## Per-tool authorization

```python
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_access_token     # SDK: mcp.server.auth.middleware.auth_context


def require_scope(scope: str) -> None:
    token = get_access_token()
    if token is None or scope not in token.scopes:
        raise ToolError(f"This action needs the '{scope}' scope")


@mcp.tool(annotations={"destructiveHint": True})
def refund_order(order_id: str, amount_cents: int) -> RefundResult:
    """Refund part or all of an order. Requires the orders.write scope."""
    require_scope("orders.write")
    ...
```

Never accept `user_id`, `tenant_id` or `role` as tool arguments for authorization; derive them from the token.

## Sharing dependencies safely

```python
from fastapi import Depends
from fastmcp.dependencies import Depends as MCPDepends

DbDep = Annotated[Session, Depends(get_session), MCPDepends(get_session)]
```

Both frameworks must be able to resolve every sub-dependency. A dependency that reads FastAPI's `Request` or a
FastAPI security scheme does not work under FastMCP; for the caller's identity in tools use `get_access_token()`,
for headers `fastmcp.dependencies.CurrentHeaders()`.

## Hardening checklist

- [ ] Auth on the MCP server; `StaticTokenVerifier` only under `tests/`
- [ ] Audience (or resource) validation on; issuer pinned; algorithm allowlist
- [ ] Scope check inside every write/destructive tool
- [ ] `mask_error_details=True` (default with `app.mcp()`); expected errors raised as `ToolError`
- [ ] `FASTAPI_PUBLIC_URL` / `allowed_hosts` set to the public host only; `allowed_origins` exact
- [ ] No global `CORSMiddleware` with FastMCP OAuth (route B); CORS exposes `Mcp-Session-Id` for browser clients (route C)
- [ ] Generated (`from_fastapi`) tools use a least-privilege service token, never an admin key
- [ ] Rate limiting and request size limits (`FastAPI(max_body_size=...)`) cover `/mcp`
- [ ] Tool calls logged with client ID and tool name, without argument values that may hold personal data
- [ ] Prompt injection: tools that act on data from users or the web never run actions without confirmation
