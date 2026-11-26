# Migration Plan Template

## Capability map

| Capability | Legacy entry points | Data (tables) | Dependencies | Change frequency | Business value of moving |
|------------|---------------------|---------------|--------------|------------------|--------------------------|
| Product search | /search, /api/products?q= | products, stock | catalogue | Weekly | High (slow, losing sales) |
| Order history | /account/orders | orders, order_lines | customers | Monthly | Medium |
| Invoicing | Batch job + /invoices | invoices, ledger | orders, tax | Quarterly | Low, high risk |

## Ordering slices

Start with: high value, low coupling, read-heavy (search, catalogue views). Leave: highly coupled write paths and
compliance-critical logic until the platform, data sync and team are proven. Each slice should be user-visible or retire
measurable legacy.

## Slice plan

| Slice | Interception | Data strategy | Verification | Rollout | Rollback | Legacy retired |
|-------|--------------|---------------|--------------|---------|----------|----------------|
| 1 Search | Gateway route /search | CDC products -> search index | Compare results for sampled queries | 5% -> 100% by flag | Route back | Search module, 12k LOC |
| 2 Order history | Gateway route /account/orders | CDC orders -> read model | Shadow reads diff | Per user cohort | Route back | Order views |
| 3 Checkout | Route POST /orders | New system owns orders; sync back to legacy for invoicing | Parallel run of pricing | Canary by market | Route back + reverse sync | Checkout code |

## Routing examples

```nginx
upstream legacy     { server legacy.internal:8080; }
upstream new_search { server search.internal:8080; }
upstream new_orders { server orders.internal:8080; }
map $cookie_new_orders $orders_backend { "1" new_orders; default legacy; }   # cohort by cookie/flag

location /search          { proxy_pass http://new_search; }
location /account/orders  { proxy_pass http://$orders_backend; }
location /                { proxy_pass http://legacy; }
```
Gateways/feature flags allow percentage and cohort routing (Kubernetes HTTPRoute weights, Envoy runtime fractions,
LaunchDarkly/Unleash in the app).

## Progress metrics

Share of traffic served by the new system; legacy endpoints/routes remaining; legacy LOC/tables retired; incidents per
slice; lead time for changes in migrated areas vs legacy.

## Sources

Martin Fowler, "StranglerFigApplication" (2004, updated 2024); Sam Newman, *Monolith to Microservices* (strangler fig,
parallel run, decorating collaborator, CDC); Microsoft Azure Architecture Center, "Strangler Fig pattern".
