# FastAPI Production Hardening Checklist

Work through this list before a FastAPI service takes public traffic. Each item names the setting and the failure it
prevents.

## Transport and hosts

| Item | How | Prevents |
|------|-----|----------|
| TLS terminates at a trusted proxy | Ingress / Front Door / App Gateway; HTTPS-only on the platform | Credential sniffing |
| Proxy headers only from the proxy | `fastapi run --proxy-headers --forwarded-allow-ips 10.0.0.0/8` (or the proxy IP) | Spoofed client IP and scheme, wrong redirect URLs |
| Host allowlist | `app.add_middleware(TrustedHostMiddleware, allowed_hosts=["api.example.com", "*.example.com"])` | Host-header attacks, cache poisoning |
| HTTPS redirect at the edge | Platform setting; `HTTPSRedirectMiddleware` only if nothing upstream does it | Mixed content |
| Path prefix behind a proxy | `fastapi run --root-path /api` (the `FastAPI(root_path=)` argument is deprecated) | Broken docs and redirects |

## Browser-facing settings

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,          # exact origins, from config per environment
    allow_credentials=True,                       # only if you use cookies
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    max_age=600,
)
```

- Never use `allow_origins=["*"]` with credentials. Avoid regexes like `https://.*\.example\.com` unless you control
  every subdomain.
- If the app also serves MCP with FastMCP OAuth, don't wrap the whole app in CORS. See
  [fastapi-mcp-server-builder](../../fastapi-mcp-server-builder/SKILL.md).
- Security headers for HTML/doc pages (small middleware or set at the proxy): `Strict-Transport-Security`,
  `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and a `Content-Security-Policy` that allows the
  Swagger UI CDN only where `/docs` is enabled.

## Input limits

```python
app = FastAPI(max_body_size=1 * 1024 * 1024, form_limits={"max_fields": 50, "max_files": 5})
uploads = APIRouter(prefix="/uploads", max_body_size=100 * 1024 * 1024)
```

- `max_body_size` counts streamed and chunked bytes and returns `413`. Exceeding `form_limits` returns `400`.
- Middleware that reads the body runs under the app-level limit.
- In models: `Field(max_length=...)` on strings, `Field(max_length=...)` on lists, `ge`/`le` on numbers,
  `extra="forbid"` on create/update bodies (mass-assignment protection).
- Very large files go straight to object storage with presigned URLs:
  [file-upload-api-designer](../../../backend-apis/file-upload-api-designer/SKILL.md).

## Abuse controls

- Rate limit per principal and per IP at the edge (API Management, Front Door WAF, nginx). Use an in-app limiter
  (Redis token bucket) only for business rules such as "5 OTP attempts per hour".
- Lock out or slow down credential endpoints. Return the same error and similar timing for "no such user" and "wrong
  password".
- Use `Depends(..., max_concurrency=n)` (0.163+) to stop one expensive dependency from exhausting a pool. This is not
  a rate limit.
- Use idempotency keys on payment-like POSTs:
  [idempotency-key-designer](../../../backend-apis/idempotency-key-designer/SKILL.md).

## Errors and logging

```python
@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    logger.exception("unhandled error", extra={"path": request.url.path})
    return JSONResponse(status_code=500, content={"type": "about:blank", "title": "Internal Server Error"})
```

- Never return `str(exc)`, tracebacks, SQL or upstream response bodies.
- Don't log `Authorization`, cookies, API keys, passwords or full request bodies with PII. Redact these in the logging
  filter and in the OpenTelemetry Collector
  ([opentelemetry-tracing-instrumenter](../../../backend-apis/opentelemetry-tracing-instrumenter/SKILL.md)).
- Keep `debug=False` (the default) in production.

## Docs and metadata

- Private API: `FastAPI(openapi_url=None)` in production, which also disables `/docs` and `/redoc`. Or serve them
  behind an auth dependency on a custom docs route.
- Public API: keep the docs, but strip internal routes with `include_in_schema=False`.
- Don't put version banners or stack names in a `Server` header (`--no-server-header` on Uvicorn if you run it directly).

## Secrets and configuration

- Use `pydantic-settings` with `SecretStr` and no defaults for secrets, so the app fails at startup when one is missing.
- Never commit `.env`. Ship `.env.example` with placeholders.
- In Azure, use managed identity for data services and Key Vault references for the rest:
  [azure-identity-rbac-designer](../../../../cloud/azure/azure-identity-rbac-designer/SKILL.md).
- Rotate signing keys with overlapping validity. JWKS makes this automatic for OIDC.

## Outbound calls (SSRF)

- Validate user-supplied URLs: scheme `https`, the host in an allowlist, and a resolved IP outside private, loopback
  and link-local ranges (169.254.169.254 is the cloud metadata endpoint).
- Use one shared `httpx2.AsyncClient` with timeouts, as a lifespan dependency. Never `verify=False`. If you need a
  private CA, pass it with `verify=ssl_context`.

## Supply chain

- Pin with a lockfile (`uv lock`) and scan it in CI (`pip-audit`, Dependabot, or GitHub's dependency review).
- Keep FastAPI current. Several 2026 releases changed validation behaviour (`strict_content_type` in 0.132, null versus
  omitted in 0.151, form handling in 0.147-0.162). Upgrade with tests:
  [fastapi-code-enhancer](../../fastapi-code-enhancer/SKILL.md).

## Verification

```bash
python scripts/security_audit.py src/app --min-severity medium
curl -si https://api.example.com/orders/1 | head -1                       # expect 401
curl -si -X OPTIONS -H "Origin: https://evil.example" -H "Access-Control-Request-Method: GET" \
     https://api.example.com/orders | grep -i access-control-allow-origin  # expect nothing
head -c 2000000 /dev/zero | curl -si -X POST --data-binary @- -H "Content-Type: application/json" \
     https://api.example.com/orders | head -1                              # expect 413
```
