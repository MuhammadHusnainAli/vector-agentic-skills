# Dependency Patterns and Testing

## Current user with OAuth2 scopes

```python
from typing import Annotated

import jwt                                            # PyJWT (python-jose is no longer recommended)
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import OAuth2PasswordBearer, SecurityScopes

oauth2 = OAuth2PasswordBearer(tokenUrl="/v1/auth/token", scopes={"orders:read": "Read orders", "orders:write": "Write orders"})


def get_current_user(
    security_scopes: SecurityScopes,
    token: Annotated[str, Depends(oauth2)],
    settings: SettingsDep,
) -> User:
    try:
        claims = jwt.decode(token, settings.jwt_public_key, algorithms=["RS256"],
                            audience=settings.jwt_audience, issuer=settings.jwt_issuer)
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token", headers={"WWW-Authenticate": "Bearer"})
    granted = set(claims.get("scope", "").split())
    if missing := set(security_scopes.scopes) - granted:
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Missing scopes: {' '.join(sorted(missing))}")
    return User(id=claims["sub"], scopes=granted)


CurrentUserDep = Annotated[User, Depends(get_current_user)]
OrdersReader = Annotated[User, Security(get_current_user, scopes=["orders:read"])]
OrdersWriter = Annotated[User, Security(get_current_user, scopes=["orders:write"])]
```

`Security()` adds the scopes to OpenAPI and accumulates them through sub-dependencies. Since 0.144, security
dependencies also work on WebSocket routes. Full auth hardening is in
[fastapi-security-hardener](../../fastapi-security-hardener/SKILL.md).

## Tenant context

```python
def get_tenant(user: CurrentUserDep, x_tenant_id: Annotated[str, Header()]) -> Tenant:
    if x_tenant_id not in user.tenant_ids:
        raise HTTPException(403, "Not a member of this tenant")
    return Tenant(id=x_tenant_id)

TenantDep = Annotated[Tenant, Depends(get_tenant)]

def get_tenant_session(session: SessionDep, tenant: TenantDep) -> Session:
    session.info["tenant_id"] = tenant.id      # used by a query filter or Postgres RLS (SET app.tenant_id)
    return session
```

Isolation strategies: [multi-tenant-api-designer](../../../backend-apis/multi-tenant-api-designer/SKILL.md).

## Parameter groups: model, not dependency

Use a parameter model for pure input groups. A dependency is for logic or I/O.

```python
Page = Annotated[Pagination, Query()]          # good: validated query group
def pagination(limit: int = 20, offset: int = 0): ...   # avoid: dependency that only unpacks fields
```

## Context-manager dependencies (0.168+)

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def redis_lock(redis: RedisDep, key: str) -> AsyncIterator[None]:
    async with redis.lock(f"lock:{key}", timeout=10):
        yield

# FastAPI enters the context manager and injects the yielded value;
# scripts can use `async with redis_lock(redis, "job"):` directly.
LockDep = Annotated[None, Depends(redis_lock)]
```

## Dependency caching within a request

FastAPI calls each dependency once per request and reuses the value everywhere it's declared, which is how
`CurrentUserDep` in a router dependency and in the handler share one token decode. `use_cache=False` forces a fresh
call. Don't combine it with `max_concurrency`, because that can deadlock. `scope="lifespan"` requires
`use_cache=True`.

## Testing with overrides

```python
from fastapi.testclient import TestClient

def fake_partner():
    yield FakePartnerClient()

def test_quote(monkeypatch):
    app.dependency_overrides[partner_client] = fake_partner     # override the function, not the alias
    app.dependency_overrides[get_current_user] = lambda: User(id="u1", scopes={"orders:read"})
    try:
        with TestClient(app) as client:                         # lifespan starts here, with overrides applied
            assert client.get("/quotes/MSFT").status_code == 200
            assert client.get("/quotes/MSFT").status_code == 200  # same lifespan value for both requests
    finally:
        app.dependency_overrides.clear()
```

- Set overrides **before** entering `with TestClient(app)`. Lifespan dependencies are resolved at startup.
- Override the dependency function used in `Depends(...)`, not the `Annotated` alias.
- To test a lifespan dependency's setup and cleanup, count calls in a fake and assert setup and cleanup each ran once
  after the `with` block exits.
- Async tests: `httpx2.AsyncClient(transport=httpx2.ASGITransport(app), base_url="http://test")`. ASGITransport does
  not run the lifespan, so wrap the app with a lifespan manager or use `TestClient` for lifespan-dependent tests.

More: [fastapi-testing-strategist](../../fastapi-testing-strategist/SKILL.md).
