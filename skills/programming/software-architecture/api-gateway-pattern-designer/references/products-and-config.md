# Products and Configuration

## Products

| Product | Type | Strengths | Watch |
|---------|------|-----------|-------|
| AWS API Gateway (REST/HTTP), ALB | Managed | Lambda integration, usage plans, IAM/Cognito | Per-request cost at scale, 29 s default integration timeout |
| Azure API Management | Managed | Policies, developer portal, multi-region tiers | Cost of premium tiers |
| Google Apigee | Managed | Full API management, analytics, monetisation | Cost, complexity |
| Kong (OSS/Enterprise/Konnect) | Self-hosted or SaaS | Plugins, decK config as code, Kubernetes ingress | Plugin sprawl |
| Envoy Gateway / Istio ingress / Contour | Self-hosted | Kubernetes Gateway API, Envoy performance | Envoy expertise |
| NGINX / NGINX Gateway Fabric | Self-hosted | Performance, familiarity | Advanced features in Plus |
| Traefik | Self-hosted | Easy Kubernetes integration | |
| Cloudflare API Shield / edge | Edge SaaS | Global edge, WAF, bot protection | Vendor features vary by plan |

## Kubernetes Gateway API

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata: { name: orders, namespace: orders }          # owned by the orders team
spec:
  parentRefs: [{ name: public-gateway, namespace: platform }]   # gateway owned by platform
  hostnames: ["api.example.com"]
  rules:
    - matches: [{ path: { type: PathPrefix, value: /v1/orders } }]
      timeouts: { request: 10s }
      backendRefs:
        - { name: orders-v1, port: 8080, weight: 90 }
        - { name: orders-v2, port: 8080, weight: 10 }      # canary
```
Platform owns the Gateway (listeners, TLS, global policies); teams own HTTPRoutes in their namespaces.

## Kong declarative config (decK)

```yaml
services:
  - name: orders
    url: http://orders.orders.svc:8080
    routes: [{ name: orders, paths: [/v1/orders] }]
    plugins:
      - { name: jwt }
      - { name: rate-limiting, config: { minute: 600, policy: redis } }
      - { name: request-size-limiting, config: { allowed_payload_size: 1 } }
```

## Latency and HA

- Budget 1-5 ms gateway overhead per hop; measure with and without plugins.
- Run in at least 3 zones; autoscale on CPU/connections; load test the gateway itself.
- Health checks, outlier detection and retries with budgets towards upstreams; timeouts per route.

## Versioning via routing

Route `/v1` and `/v2` (or header-based versions) to different deployments; add `Deprecation` and `Sunset` headers for old
versions at the gateway; track usage per version to know when to retire.
