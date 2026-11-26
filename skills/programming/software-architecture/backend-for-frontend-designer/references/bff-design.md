# BFF Design

## Ownership

The team building the client owns its BFF: they change screen and API together in one release, without waiting for a
backend team. Domain services stay owned by domain teams. Shared concerns (auth libraries, HTTP clients, tracing) come
from a platform template.

## Boundary rules

| BFF may | BFF must not |
|---------|--------------|
| Aggregate responses from several services | Decide prices, eligibility, permissions on domain data |
| Rename, filter and reshape fields for the client | Write to several services' data stores directly |
| Format for display (dates, currency) per locale | Hold business state of its own (beyond caches/sessions) |
| Handle client-specific auth flows | Become the only place a rule exists |
| Apply feature flags for UI variants | Call other BFFs |

If two BFFs need the same logic, it belongs in a domain service (or a shared domain API), not copied.

## Token-handler pattern (SPA)

The SPA never holds OAuth tokens. The BFF performs the authorization code flow, keeps tokens server-side (or in encrypted
HttpOnly cookies), issues a same-site session cookie to the SPA, and attaches access tokens to downstream calls. Removes
token theft via XSS from the browser.

## Mobile versioning

- Old app versions stay in use for months: keep responses backward compatible (additive fields; never remove or change
  types without a new endpoint/version).
- Send app version in headers; the BFF can adapt responses or prompt for upgrade (minimum supported version).
- Server-driven UI (layouts described by the BFF) reduces release coupling for content screens.

## BFF vs GraphQL

| | BFF (REST/RPC) | GraphQL |
|---|----------------|---------|
| Shape per screen | Hand-written endpoint per screen | Client queries what it needs |
| Ownership | Client team | Often a shared graph with domain-owned subgraphs |
| Caching | HTTP caching easy | Needs persisted queries/CDN support |
| Fits | Few clients, distinct needs | Many clients, rapid UI iteration |
A GraphQL server per client experience is also a BFF.

## Sources

Sam Newman, "Backends For Frontends" (samnewman.io) and *Building Microservices*; Phil Calçado, "The Back-end for
Front-end Pattern" (SoundCloud); Curity, "The Token Handler Pattern".
