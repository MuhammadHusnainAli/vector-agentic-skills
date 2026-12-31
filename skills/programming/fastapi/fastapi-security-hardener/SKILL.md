---
name: fastapi-security-hardener
description: "Secure FastAPI services on FastAPI 0.170+: OAuth2 bearer tokens validated with PyJWT (algorithms, issuer, audience, JWKS for Entra ID/Auth0/Keycloak), Argon2 password hashing with pwdlib, Security() scopes and role checks as Annotated dependencies, API keys compared in constant time, CORS with exact origins, TrustedHostMiddleware, request body and form limits, rate limiting, security headers, secrets from pydantic-settings or Key Vault, safe error responses, SQL injection and SSRF defences, WebSocket auth and protecting app.mcp() MCP tools, which FastAPI dependencies don't cover. Ships an AST auditor that flags JWT decoding without algorithms, python-jose, CORS * with credentials, hardcoded secrets, weak password hashing, timing-unsafe comparisons, dynamic SQL, verify=False, leaked exception text, missing body limits and unauthenticated MCP servers. Use when adding authentication or authorization to FastAPI, reviewing a FastAPI app for security, or hardening it before production."
metadata:
  category: programming
  subcategory: fastapi
  version: "1.0.0"
---

# FastAPI Security Hardener

FastAPI gives you the pieces for security but switches none of them on. `OAuth2PasswordBearer` only reads a header.
It does not validate anything. CORS, host checks, body limits and docs exposure are all open until you configure them.
Older tutorials still show `python-jose` and `passlib`, both unmaintained. FastAPI dependencies, even global ones, do
not protect an MCP server created with `app.mcp()`. This skill adds authentication and authorization the FastAPI way,
with dependencies and `Security()` scopes, and hardens the rest of the request path before production.

## Trigger Conditions

Activate this skill when the user:
- Adds login, JWT/OAuth2, API keys, roles or scopes to a FastAPI app
- Validates tokens from Entra ID (Azure AD), Auth0, Keycloak, Cognito or another OIDC provider
- Asks for a security review of FastAPI code or a pre-production hardening pass
- Exposes an MCP server, WebSocket or file upload from FastAPI and needs it protected

Token design and flows: [jwt-auth-flow-implementer](../../backend-apis/jwt-auth-flow-implementer/SKILL.md),
[oauth2-oidc-integration-guide](../../backend-apis/oauth2-oidc-integration-guide/SKILL.md),
[rbac-permission-model-designer](../../backend-apis/rbac-permission-model-designer/SKILL.md),
[api-key-management-designer](../../backend-apis/api-key-management-designer/SKILL.md). Multi-tenant isolation:
[multi-tenant-api-designer](../../backend-apis/multi-tenant-api-designer/SKILL.md).

## Core Rules

1. **Authenticate in one dependency, reuse it everywhere.** `CurrentUserDep = Annotated[User, Depends(get_current_user)]`.
   Put it on the router (`APIRouter(dependencies=[CurrentUserDep])`) so a new route can't be added unprotected. Use
   `user: CurrentUserDep` where the handler needs the identity.
2. **Validate tokens fully.** With PyJWT, always pass `algorithms=[...]`, `audience=` and `issuer=`, and keep `exp`
   verification on. For OIDC providers, use `jwt.PyJWKClient(jwks_uri)` and cache it as a lifespan dependency. Catch
   `jwt.InvalidTokenError` and return `401` with `WWW-Authenticate: Bearer`.
3. **Prefer your identity provider to home-grown passwords.** If you must store passwords, hash them with
   `pwdlib.PasswordHash.recommended()` (Argon2). Keep a verifier for legacy hashes and rehash on successful login.
4. **Authorize with scopes or permissions, not ad-hoc ifs.** `Security(get_current_user, scopes=["orders:write"])`
   plus `SecurityScopes` in the dependency, or a `require_permission("orders:write")` dependency factory. Check
   object-level ownership in the service or repository. Most API breaches are broken object-level authorization (BOLA).
5. **API keys:** look them up by a hashed prefix and compare with `secrets.compare_digest`. Never compare with `==`, and
   never send keys in query strings (they get logged).
6. **CORS lists exact origins.** `allow_origins=["https://app.example.com"]`. `"*"` with `allow_credentials=True` is a
   misconfiguration, and browsers reject it anyway. CORS is not authentication: it doesn't stop curl.
7. **Bound every input.** `FastAPI(max_body_size=1024 * 1024)` (0.164+). Raise the limit only on upload routers. Use
   `form_limits` (0.165+) for field and file counts. Put `max_length` on strings and lists in your models.
8. **Hosts and proxies.** `TrustedHostMiddleware(allowed_hosts=[...])`. Run `fastapi run --proxy-headers` with
   `--forwarded-allow-ips` set to your proxy's address, so client IPs and schemes can't be spoofed.
9. **Secrets come from the environment.** Load them with `pydantic-settings`, typed as `SecretStr`, with no defaults. In
   Azure, use Key Vault references or managed identity ([azure-identity-rbac-designer](../../../cloud/azure/azure-identity-rbac-designer/SKILL.md)).
10. **Errors don't leak.** Log the exception with a request ID. Return a generic body. Never send `str(exc)`, stack
    traces or SQL to the client.
11. **Data access:** use bound parameters only (SQLModel/SQLAlchemy `select()` or `text(":name")`). Validate outbound
    URLs against an allowlist before fetching them (SSRF).
12. **MCP and WebSockets have separate front doors.** Pass `app.mcp(auth=JWTVerifier(...))` or an `AzureProvider`.
    Use security dependencies on WebSocket routes (0.144+), and authenticate before `accept()` where you can. Details:
    [fastapi-mcp-server-builder](../fastapi-mcp-server-builder/SKILL.md).
13. **Docs exposure is a decision.** Set `openapi_url=None` for private APIs in production, or protect `/docs` behind auth.

## Workflow

```
1. MAP       -> list entry points: routers, mounted apps, app.mcp(), WebSockets, uploads, webhooks, background jobs
2. AUTHN     -> pick the IdP flow; write get_current_user with full JWT validation (references/auth-patterns.md)
3. AUTHZ     -> scopes/permissions per route + object-level checks in services; deny by default on routers
4. HARDEN    -> CORS, trusted hosts, body/form limits, rate limits, headers, docs exposure (references/hardening-checklist.md)
5. SECRETS   -> pydantic-settings SecretStr, no defaults; Key Vault / managed identity in the cloud
6. AUDIT     -> python scripts/security_audit.py src/app ; fix high/medium findings
7. TEST      -> 401/403 tests per route, expired/forged tokens, other-tenant IDs, CORS preflight (fastapi-testing-strategist)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FSH001 | high | `jwt.decode()` without `algorithms=`, or with signature/expiry/audience verification off |
| FSH002 | medium | `python-jose` imported (unmaintained) |
| FSH003 | high | CORS `allow_origins=["*"]` together with `allow_credentials=True` |
| FSH004 | high | Hardcoded secret or a secret field with a literal default |
| FSH005 | medium | Weak password hashing (md5/sha1/sha256, weak passlib schemes) |
| FSH006 | high | Token/key/signature compared with `==` instead of `compare_digest` |
| FSH007 | high | SQL built with f-strings, `%` or `+` passed to `execute()`/`text()` |
| FSH008 | medium | `verify=False` on HTTP calls |
| FSH009 | medium | Exception text returned in `HTTPException.detail` |
| FSH010 | medium | `FastAPI()` without `max_body_size` |
| FSH011 | low | Docs and `openapi.json` public by default |
| FSH012 | medium | Security scheme declared but never used by a dependency |
| FSH013 | medium | `app.mcp()` without `auth=` |

## Output

For a build request: the auth dependency module (`src/app/core/security.py`), the settings fields, router wiring,
scope and permission checks, and the tests that prove 401/403. For a review: findings by code with file:line, the
fixed code, and a short hardening checklist marked done or todo.

## Scripts

```bash
python scripts/security_audit.py src/app                    # audit a project
python scripts/security_audit.py src/app --min-severity medium
python scripts/security_audit.py src/app/main.py --json     # machine-readable
```

The auditor is static. It finds patterns, not every vulnerability. Pair it with authorization tests and a dependency
scanner (`pip-audit`, `uv pip audit` or GitHub Dependabot).

## Additional Resources

| File | Content |
|------|---------|
| [auth-patterns.md](references/auth-patterns.md) | PyJWT + JWKS validation (Entra ID example), pwdlib hashing, scopes with `SecurityScopes`, permission factories, API keys, WebSocket and MCP auth, tests |
| [hardening-checklist.md](references/hardening-checklist.md) | CORS, trusted hosts, proxies, body/form limits, rate limiting, security headers, docs exposure, secrets, SSRF, logging, dependency scanning |
