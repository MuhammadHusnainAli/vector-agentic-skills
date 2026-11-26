# Gateway Topologies

| Topology | Fits | Risk |
|----------|------|------|
| Single edge gateway | Small/medium platforms, one team | Becomes a bottleneck and blast radius as teams grow |
| Edge gateway + BFF per client | Web/mobile with different needs | BFF sprawl; keep BFFs thin |
| Gateway per domain/team (federated) | Many teams, independent release | Inconsistent policies unless shared modules/templates |
| Edge gateway + internal gateway | Partner/external vs internal APIs with different policies | Double hop latency |
| Edge gateway + service mesh | Many services, mTLS and traffic policy inside | Two control planes to operate |

## Ownership models

- **Central platform owns the gateway, teams own routes**: routes and policies as code in each team's repo (Kubernetes
  HTTPRoute objects, decK files), merged by automation with guardrails. Platform owns global policies.
- **Fully federated**: each domain runs its gateway from a platform template. Good for large orgs; needs policy-as-code.

## Gateway vs BFF vs mesh

| Concern | Gateway | BFF | Mesh |
|---------|---------|-----|------|
| North-south (client to platform) | Yes | Yes (client-specific) | No |
| East-west (service to service) | Sometimes (internal gateway) | No | Yes |
| Client-specific shaping/aggregation | No | Yes | No |
| mTLS between services | No | No | Yes |

## Public API concerns

API keys and OAuth clients per consumer, usage plans and quotas per tier, developer portal with docs and key management,
analytics per consumer, deprecation notices (Sunset/Deprecation headers), monetisation if relevant.

## Multi-tenant

Tenant identification at the edge (host, header, token claim), per-tenant rate limits and quotas, routing to tenant
cells/shards, noisy-neighbour protection.

## Sources

Chris Richardson, microservices.io "API Gateway" and "Backends for Frontends" patterns; Sam Newman, *Building
Microservices* (2nd ed.); Kubernetes Gateway API documentation.
