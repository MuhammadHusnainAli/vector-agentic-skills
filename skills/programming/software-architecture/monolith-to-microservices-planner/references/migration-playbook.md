# Migration Playbook

## Readiness checklist

- [ ] Each service can be built, tested and deployed independently (pipeline templates)
- [ ] Distributed tracing, centralised logs, metrics and alerting with service ownership
- [ ] Service template/platform: runtime, config, secrets, networking, service discovery
- [ ] Contract testing between services (Pact or schema checks)
- [ ] Teams own services end to end, including on-call
- [ ] A way to route traffic between monolith and services (proxy, gateway, feature flags)

If several boxes are empty, spend the first quarter here; extracting services without them multiplies incidents.

## Extraction patterns

| Pattern | How | Use when |
|---------|-----|----------|
| Strangler fig | Proxy routes some endpoints to the new service; grow the share | Functionality is reachable via HTTP/UI routes |
| Branch by abstraction | Introduce an interface inside the monolith, implement it twice (old in-process, new remote), switch with a flag | Functionality called internally, not via routes |
| Parallel run | Call both implementations, compare results, serve the old one | High-risk logic (pricing, billing) |
| Decorating collaborator | Proxy calls the monolith, then triggers the new service with the result | Adding behaviour without touching the monolith |
| Change data capture | Stream monolith table changes to the new service | New service needs monolith data before ownership moves |

## Roadmap template

| Step | Capability | Pattern | Data moved | Goal metric | Rollback |
|------|------------|---------|------------|-------------|----------|
| 1 | Notifications | Strangler fig on /notify | notification_log | Team B deploys daily | Route back to monolith |
| 2 | Search | CDC into search index | (read model only) | Search p99 < 200 ms | Feature flag |
| 3 | Pricing | Branch by abstraction + parallel run | price_lists, discounts | Pricing changes without full release | Flag to in-process implementation |

## Metrics

DORA metrics per team (deployment frequency, lead time for changes, change failure rate, time to restore), plus the
specific goal (scale, isolation, cost). Measure before and after every step.

## Stop criteria

Stop or pause when the goal metrics are met, when the remaining monolith changes rarely, or when each new extraction
costs more than it returns. A "majestic monolith" core plus a few services is a legitimate end state.

## Sources

Sam Newman, *Monolith to Microservices*; Martin Fowler, "StranglerFigApplication" and "BranchByAbstraction"; Nicole
Forsgren et al., *Accelerate* (DORA metrics).
