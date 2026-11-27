---
name: backend-for-frontend-designer
description: "Design Backends for Frontends (BFFs): a thin server per client experience (web, iOS, Android, partner, TV) owned by the team that builds that client, which aggregates and shapes downstream APIs for that client's screens. Covers when a BFF beats a general-purpose API or GraphQL, ownership and team alignment, responsibilities (aggregation, response shaping, client-specific auth flows such as the token-handler pattern for SPAs, caching, feature flags) versus what stays in domain services, parallel fan-out with timeouts and partial responses, resilience to slow downstreams, avoiding duplicated business logic across BFFs, versioning with mobile app release cycles, GraphQL or REST for the BFF, Next.js/Remix server layers as BFFs, and observability. Reviews designs for business rules in BFFs, one BFF shared by all clients, sequential downstream calls, missing timeouts and fallbacks, and BFFs that break old app versions. Use when designing client-facing API layers for multiple frontends."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Backend for Frontend Designer

A mobile home screen that needs data from six services shouldn't make six calls over a cellular network, and the web app
shouldn't receive the 40 fields the TV app needs. A Backend for Frontend (Sam Newman, Phil Calçado at SoundCloud) is a
small server per client experience. It's owned by the client team, fans out to domain services in parallel inside the
data centre, and returns exactly what each screen needs. It goes wrong when business rules creep in and get duplicated
across BFFs, when one "BFF" serves every client, or when it calls downstreams sequentially without timeouts.

## Trigger Conditions

Activate this skill when the user:
- Builds several frontends (web, mobile, partner, devices) on top of microservices
- Has chatty clients, over-fetching or client-specific logic leaking into domain services
- Considers BFFs vs a general-purpose API vs GraphQL federation

Edge concerns: [api-gateway-pattern-designer](../api-gateway-pattern-designer/SKILL.md). GraphQL BFFs: [graphql-schema-designer](../../backend-apis/graphql-schema-designer/SKILL.md), [graphql-resolver-writer](../../backend-apis/graphql-resolver-writer/SKILL.md).

## When to Use a BFF

| Situation | Choice |
|-----------|--------|
| One client, simple needs | Call domain APIs directly (through the gateway) |
| Several clients with different screens, networks, release cycles | BFF per client experience |
| Many clients, flexible queries, strong schema governance | GraphQL (federated) possibly as the BFF layer |
| SPA needing secure token handling | BFF with the token-handler pattern (cookies to the SPA, tokens server-side) |

## Workflow

```
1. CLIENTS   -> experiences, owning teams, release cycles (mobile versions live for months) (references/bff-design.md)
2. SCREENS   -> data needed per screen; downstream services per screen
3. BOUNDARY  -> BFF does aggregation/shaping/client auth; domain rules stay in services
4. CALLS     -> parallel fan-out, per-call timeouts, partial responses with fallbacks (references/bff-implementation.md)
5. VERSION   -> compatibility with old app versions; additive changes; feature flags
6. OPERATE   -> owned and on-called by the client team; tracing across fan-out
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| BF001 | high | Business rules (pricing, eligibility) implemented in BFFs and duplicated across them |
| BF002 | high | Sequential downstream calls or no per-call timeouts (latency adds up, one slow service stalls the screen) |
| BF003 | medium | One BFF serving all clients (becomes a general-purpose API with client-specific hacks) |
| BF004 | medium | Breaking response changes that crash old mobile app versions |
| BF005 | medium | BFF owned by a separate backend team instead of the client team |
| BF006 | low | No caching or request coalescing for shared reference data |

## Output

BFF map per client with ownership, screen-to-service mapping, responsibility boundary, implementation with parallel calls
and fallbacks, versioning approach, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [bff-design.md](references/bff-design.md) | Ownership, boundaries, token-handler pattern, versioning for mobile, BFF vs GraphQL, sources |
| [bff-implementation.md](references/bff-implementation.md) | Parallel fan-out with timeouts and partial responses (TypeScript, Kotlin, Go), caching, observability |
