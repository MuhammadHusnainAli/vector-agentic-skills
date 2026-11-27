---
name: api-gateway-pattern-designer
description: "Design the API gateway layer: what belongs in a gateway (routing, TLS, authentication and token validation, rate limits and quotas, request size limits, CORS, caching, observability, API keys and developer portal) and what doesn't (business logic, orchestration that should live in a BFF or service), topology choices (single edge gateway, gateway per domain, BFF per client, internal vs external gateways, gateway plus service mesh), product choice (Kong, Envoy Gateway, NGINX, Traefik, AWS API Gateway, Azure API Management, Apigee, Cloudflare), Kubernetes Gateway API, high availability and latency budget, configuration as code, versioning and deprecation, and multi-tenant concerns. Reviews designs for business logic in the gateway, a single shared gateway as a team bottleneck, auth only at the edge with trusted internal traffic, missing timeouts and limits, and gateway config edited by hand in a console. Use when designing or reviewing an API gateway."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# API Gateway Pattern Designer

An API gateway is the front door: every external request passes through it, which makes it the right place for
concerns that apply to all APIs (TLS, authentication, rate limits, request limits, logging) and the wrong place for
anything specific to one product. Gateways that accumulate transformation scripts and orchestration logic become a
second monolith that every team queues to change. This skill decides what the gateway does, how many gateways there are
and who owns them, picks a product, and keeps the configuration in code.

## Trigger Conditions

Activate this skill when the user:
- Designs the edge of a microservices or API platform
- Chooses an API gateway product or Kubernetes Gateway API implementation
- Has a gateway that became a bottleneck, a single point of failure or a dumping ground for logic

Client-specific aggregation: [backend-for-frontend-designer](../backend-for-frontend-designer/SKILL.md). East-west traffic: [service-mesh-adoption-evaluator](../service-mesh-adoption-evaluator/SKILL.md).
Rate limiting design: [rate-limiter-system-designer](../rate-limiter-system-designer/SKILL.md). API design: [rest-api-endpoint-designer](../../backend-apis/rest-api-endpoint-designer/SKILL.md).

## Responsibilities

| In the gateway | Not in the gateway |
|----------------|--------------------|
| TLS termination, HTTP/2/3 | Business rules and validation beyond schema |
| Routing by host/path/header, canary weights | Orchestrating several services per request (BFF/service) |
| Authentication (JWT validation, OAuth introspection, API keys, mTLS) | Fine-grained authorisation on domain data |
| Rate limits, quotas, request size and timeout limits | Data transformation per client (BFF) |
| CORS, security headers, WAF integration | Long-running work |
| Access logs, metrics, trace propagation | Service-specific caching rules hidden from the owning team |
| Developer portal, API keys, usage plans (public APIs) | |

## Workflow

```
1. SCOPE     -> external, partner, internal APIs; clients; traffic volume (references/gateway-topologies.md)
2. DUTIES    -> table above; anything else goes to BFFs or services
3. TOPOLOGY  -> one edge gateway, per-domain gateways, BFFs, internal gateway or mesh
4. PRODUCT   -> managed vs self-hosted; features; latency; cost per million requests (references/products-and-config.md)
5. SECURITY  -> edge auth + service-level authorisation (zero trust inside); limits and timeouts everywhere
6. OPERATE   -> HA across zones, config as code with review, canary releases of config, dashboards
7. EVOLVE    -> versioning and deprecation through routing; ownership model for routes
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| GW001 | high | Business logic or multi-service orchestration in gateway plugins/scripts |
| GW002 | high | Internal services trust any request from the gateway network (no service-level authn/z) |
| GW003 | medium | One central gateway team must change config for every API (bottleneck) |
| GW004 | medium | No timeouts, body size limits or rate limits at the edge |
| GW005 | medium | Gateway configured by hand in a console, no version control |
| GW006 | low | Single-zone deployment or no load test of the gateway itself |

## Output

Responsibility split, topology with ownership, product recommendation, configuration as code, security model, operations
plan and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [gateway-topologies.md](references/gateway-topologies.md) | Topologies, ownership models, gateway vs BFF vs mesh, multi-tenant and public API concerns, sources |
| [products-and-config.md](references/products-and-config.md) | Product comparison, Kubernetes Gateway API example, Kong/Envoy config, latency and HA, versioning via routing |
