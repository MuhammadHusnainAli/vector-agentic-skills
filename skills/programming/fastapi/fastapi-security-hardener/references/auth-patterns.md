# Authentication and Authorization Patterns (FastAPI 0.170+)

All examples use `Annotated` dependencies, PyJWT (`pip install "pyjwt[crypto]"`) and pwdlib
(`pip install "pwdlib[argon2]"`). They follow the layout used across the FastAPI skills: settings in
`src/app/core/config.py`, security in `src/app/core/security.py`.

## Settings

```python
# src/app/core/config.py
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="APP_", extra="ignore")

    oidc_issuer: str                      # e.g. https://login.microsoftonline.com/<tenant-id>/v2.0
    oidc_audience: str                    # e.g. api://<app-client-id> or the client ID itself
    oidc_jwks_uri: str                    # e.g. https://login.microsoftonline.com/<tenant-id>/discovery/v2.0/keys
    api_key_pepper: SecretStr             # no default: the app fails fast when it's missing
    cors_origins: list[str] = []
    openapi_url: str | None = "/openapi.json"


settings = Settings()
```

## Validating OIDC access tokens (Entra ID, Auth0, Keycloak)

```python
# src/app/core/security.py
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer, SecurityScopes
from pydantic import BaseModel

from app.core.config import settings

bearer = HTTPBearer(auto_error=False)


def jwks_client():
    # Created once per worker at startup; PyJWKClient caches signing keys and refreshes on unknown kid.
    return jwt.PyJWKClient(settings.oidc_jwks_uri, cache_keys=True, lifespan=3600)


JWKSDep = Annotated[jwt.PyJWKClient, Depends(jwks_client, scope="lifespan")]


class Principal(BaseModel):
    subject: str
    tenant_id: str | None = None
    scopes: frozenset[str] = frozenset()
    roles: frozenset[str] = frozenset()


def unauthorized(detail: str, scopes: SecurityScopes | None = None) -> HTTPException:
    challenge = "Bearer"
    if scopes and scopes.scopes:
        challenge += f' scope="{scopes.scope_str}"'
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": challenge})


def get_principal(
    security_scopes: SecurityScopes,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    jwks: JWKSDep,
) -> Principal:
    if creds is None:
        raise unauthorized("Not authenticated", security_scopes)
    try:
        key = jwks.get_signing_key_from_jwt(creds.credentials)
        claims = jwt.decode(
            creds.credentials,
            key.key,
            algorithms=["RS256"],             # never accept the token's own "alg" blindly
            audience=settings.oidc_audience,
            issuer=settings.oidc_issuer,
            options={"require": ["exp", "iat", "sub"]},
            leeway=30,
        )
    except jwt.InvalidTokenError:
        raise unauthorized("Invalid token", security_scopes)

    granted = frozenset(claims.get("scp", "").split()) | frozenset(claims.get("roles", []))
    missing = [s for s in security_scopes.scopes if s not in granted]
    if missing:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Insufficient scope",
                            headers={"WWW-Authenticate": f'Bearer error="insufficient_scope" scope="{security_scopes.scope_str}"'})
    return Principal(subject=claims["sub"], tenant_id=claims.get("tid"),
                     scopes=frozenset(claims.get("scp", "").split()), roles=frozenset(claims.get("roles", [])))


CurrentPrincipal = Annotated[Principal, Security(get_principal)]
OrdersRead = Annotated[Principal, Security(get_principal, scopes=["orders.read"])]
OrdersWrite = Annotated[Principal, Security(get_principal, scopes=["orders.write"])]
```

Entra ID specifics:
- Delegated (user) tokens carry scopes in `scp` (space-separated). App-only tokens carry app roles in `roles` (a list).
  Accept whichever your API defines, but don't let an app role stand in for a user scope by accident.
- Request v2 tokens: set `accessTokenAcceptedVersion: 2` in the app manifest so `iss` is `.../v2.0`.
- `aud` is the application ID URI (`api://...`) or the client ID, depending on how the client asked. Configure one.
- For multi-tenant apps, the issuer differs per tenant. Validate `tid` against an allowlist and build the issuer from it.

Router wiring:

```python
router = APIRouter(prefix="/orders", tags=["orders"], dependencies=[Security(get_principal)])


@router.get("/{order_id}")
def get_order(order_id: int, principal: OrdersRead, orders: OrderServiceDep) -> OrderPublic:
    return orders.get_for(principal, order_id)       # ownership/tenant check lives in the service


@router.post("", status_code=201)
def create_order(body: OrderCreate, principal: OrdersWrite, orders: OrderServiceDep) -> OrderPublic:
    return orders.create(principal, body)
```

## Issuing your own tokens (only when there is no IdP)

```python
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()          # Argon2id


def verify_and_maybe_rehash(plain: str, stored: str) -> tuple[bool, str | None]:
    valid, new_hash = password_hash.verify_and_update(plain, stored)
    return valid, new_hash                           # persist new_hash when it is not None


def issue_access_token(sub: str, scopes: list[str]) -> str:
    now = datetime.now(UTC)
    payload = {"sub": sub, "scp": " ".join(scopes), "iat": now, "exp": now + timedelta(minutes=15),
               "iss": "https://api.example.com", "aud": "orders-api"}
    return jwt.encode(payload, settings.signing_key.get_secret_value(), algorithm="HS256")
```

Prefer asymmetric keys (RS256/ES256) when other services verify your tokens. Keep access tokens short (5-15 min). Put
refresh tokens in an HttpOnly, Secure, SameSite cookie and rotate them
([session-cookie-security-configurator](../../../backend-apis/session-cookie-security-configurator/SKILL.md)).

Migrating from the old tutorial code: replace `from jose import jwt, JWTError` with `import jwt` and catch
`jwt.InvalidTokenError`. Replace `passlib.CryptContext` with pwdlib, but keep a verifier for existing bcrypt hashes so
users aren't locked out. pwdlib ships a bcrypt hasher: `PasswordHash((Argon2Hasher(), BcryptHasher()))`.

## Permission dependency factory

```python
def require(permission: str):
    def checker(principal: CurrentPrincipal, perms: PermissionStoreDep) -> Principal:
        if permission not in perms.for_principal(principal):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Forbidden")
        return principal
    return Depends(checker)


CanRefund = Annotated[Principal, require("payments.refund")]
```

Define each alias once at module level and reuse it, so the dependency is cached per request and shows up consistently
in OpenAPI.

## API keys

```python
import hashlib
import secrets

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def get_client(key: Annotated[str | None, Security(api_key_header)], keys: ApiKeyRepoDep) -> ApiClient:
    if not key or "_" not in key:
        raise HTTPException(401, detail="Invalid API key")
    prefix, _ = key.split("_", 1)                     # e.g. "ak_live_3f9c..."; prefix is indexed, never secret
    record = keys.by_prefix(prefix)
    digest = hashlib.sha256((key + settings.api_key_pepper.get_secret_value()).encode()).hexdigest()
    if record is None or not secrets.compare_digest(digest, record.key_hash) or record.revoked:
        raise HTTPException(401, detail="Invalid API key")
    return record.client
```

A SHA-256 of a random 32-byte key plus a pepper is fine for API keys. They are high-entropy, unlike passwords.

## WebSockets

```python
@app.websocket("/ws/orders")
async def orders_ws(websocket: WebSocket, principal: CurrentPrincipal):   # security deps work on WebSockets (0.144+)
    await websocket.accept()
    ...
```

Browsers can't set an `Authorization` header on a WebSocket. Use a short-lived ticket in the query string, issued by
an authenticated HTTP call, or a cookie with an Origin check. Never use a long-lived token.

## MCP servers

```python
from fastmcp.server.auth.providers.jwt import JWTVerifier

mcp = app.mcp(auth=JWTVerifier(jwks_uri=settings.oidc_jwks_uri, issuer=settings.oidc_issuer,
                               audience=settings.oidc_audience))
```

Inside tools, read the caller with FastMCP's `get_access_token()`. Never accept a user ID as a tool argument and trust
it. More, including Entra `AzureProvider`: [fastapi-mcp-server-builder](../../fastapi-mcp-server-builder/SKILL.md).

## Tests that must exist

```python
def test_requires_token(client):
    assert client.get("/orders/1").status_code == 401


def test_wrong_scope(client, token_factory):
    r = client.post("/orders", json={...}, headers={"Authorization": f"Bearer {token_factory(scopes=['orders.read'])}"})
    assert r.status_code == 403


def test_other_tenants_order_is_404(client, token_factory, order_of_other_tenant):
    r = client.get(f"/orders/{order_of_other_tenant.id}", headers={"Authorization": f"Bearer {token_factory()}"})
    assert r.status_code == 404                       # don't reveal existence
```

For unit tests, override the principal dependency (`app.dependency_overrides[get_principal] = lambda: Principal(...)`).
Keep at least one integration test that signs a real JWT with a test key and goes through `jwt.decode`.
