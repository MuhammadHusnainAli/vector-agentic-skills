# Data and Cutover

## Ownership transfer per slice

1. **Read model first**: new system builds its own store from legacy via CDC (Debezium, DMS, GoldenGate) or legacy
   events; serves reads.
2. **Dual-run writes**: writes still go to legacy; new system mirrors. Compare.
3. **Switch the writer**: new system becomes system of record; changes flow back to legacy (reverse sync via outbox/CDC)
   for remaining legacy consumers (reports, other modules).
4. **Remove reverse sync** when no legacy consumer needs the data.

Translation between models happens in an anticorruption layer owned by the new system; legacy codes and quirks never leak
into the new domain model.

## Reconciliation

Scheduled jobs compare counts, sums and samples between legacy and new stores (per day, per entity type); mismatches
alert and land in a review queue. Keep reconciliation running until the slice is fully retired.

## Parallel run

Both systems process the same input; legacy result is served; differences are logged and investigated. Required for
pricing, billing, tax, eligibility and anything regulatory. Exit criteria: difference rate below an agreed threshold for
N weeks, with every remaining difference explained.

## Dark launch

New system receives copied traffic (mirroring at the proxy) without serving users; measures latency, errors and capacity
before real traffic.

## Cutover checklist (per slice)

- [ ] Routing switch tested in both directions
- [ ] Data sync lag monitored and within limits
- [ ] Reconciliation green for the agreed period
- [ ] Runbook for rollback (including reverse data sync)
- [ ] Support and on-call briefed; dashboards for the slice
- [ ] Communication to affected users (if visible)

## Decommissioning checklist

- [ ] No traffic to legacy routes for N weeks (access logs)
- [ ] No reads/writes on legacy tables (DB audit)
- [ ] Batch jobs and integrations moved or switched off
- [ ] Data archived per retention policy; legal holds respected
- [ ] Legacy code deleted, infrastructure and licences cancelled
- [ ] Savings and outcomes reported
