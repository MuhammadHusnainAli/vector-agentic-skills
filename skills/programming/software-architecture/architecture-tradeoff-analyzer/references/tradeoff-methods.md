# Trade-off Methods

## ATAM essentials (lightweight)

1. Present business drivers and the architecture (or options).
2. Build a utility tree: quality attributes -> refined scenarios, each rated (importance, difficulty).
3. Analyse the architecture against the top scenarios. Record:
   - **Sensitivity points**: decisions a quality attribute depends on (cache TTL drives freshness and DB load).
   - **Trade-off points**: decisions affecting several attributes in opposite directions (synchronous replication:
     consistency up, latency and availability down).
   - **Risks / non-risks**: decisions that may (or safely won't) cause problems.
4. Summarise risk themes and how they threaten business drivers.
A half-day version with the team and 2-3 stakeholders catches most issues.

## Reversibility

| Type | Examples | Treatment |
|------|----------|-----------|
| One-way door (hard to reverse) | Primary database, public API contracts, cloud provider, data model of core entities | Deep analysis, spikes, broad review |
| Two-way door (cheap to reverse) | Internal library, CI tool, feature flag rollout | Decide fast, revisit |

Making a one-way door reversible (abstraction, dual-write period, contract versioning) is itself an option to score.

## Cost of delay

Waiting for certainty has a price: lost revenue, team blocked, growing workarounds. If two options are close
(WM001), the cheapest to reverse or the fastest to deliver often wins.

## Common trade-offs

| Trade-off | Tension |
|-----------|---------|
| Consistency vs availability/latency | Strong consistency needs coordination |
| Coupling vs duplication | Shared code vs independent evolution |
| Flexibility vs simplicity | Configurability and abstraction cost comprehension |
| Performance vs maintainability | Hand-optimised code vs clear code |
| Build speed now vs cost later | Shortcuts accrue interest |
| Managed service vs control | Less ops vs lock-in and limits |
| Security vs usability | Friction vs protection |
