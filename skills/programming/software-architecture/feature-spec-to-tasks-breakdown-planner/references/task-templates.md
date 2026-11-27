# Task Templates

## Task card

```markdown
### T-07 Reorder endpoint (POST /orders/{id}/reorder)
Slice: 1 (reorder with all items in stock)      Size: 1 day      Depends on: T-02 contract, T-04 migration
Done when:
- [ ] Endpoint matches the OpenAPI contract (contract test green)
- [ ] Copies lines at current prices; skips nothing (slice 1 assumes stock)
- [ ] Idempotent with Idempotency-Key
- [ ] Unit + integration tests; metrics reorder_requests_total{result}
- [ ] Behind flag `reorder`; deployed to staging
Notes / links: spec section 3.2, ADR-0021
```

## Definition of done (team-wide)

Code reviewed, tests passing in CI, deployed to staging behind a flag, observability in place, docs/changelog updated,
acceptance criteria demonstrated, no new critical findings in scans.

## Worked example: "Reorder a past order"

| # | Task | Slice | Depends on | Size |
|---|------|-------|------------|------|
| T-01 | Resolve open questions: price policy, out-of-stock behaviour (PO) | 0 | - | 0.5 d |
| T-02 | API contract + mock server | 0 | T-01 | 0.5 d |
| T-03 | Feature flag `reorder` | 0 | - | 0.25 d |
| T-04 | Migration: reorder_source_order_id column | 1 | - | 0.5 d |
| T-05 | Skeleton: button -> endpoint returning 501 -> deployed | 0 | T-02, T-03 | 0.5 d |
| T-06 | Frontend: reorder button + confirmation on order detail | 1 | T-02 | 1 d |
| T-07 | Backend: reorder endpoint (all in stock) | 1 | T-02, T-04 | 1 d |
| T-08 | E2E test + 10% rollout | 1 | T-06, T-07 | 0.5 d |
| T-09 | Out-of-stock items skipped with message | 2 | T-07 | 1 d |
| T-10 | Analytics events + dashboard | 2 | T-08 | 0.5 d |
| T-11 | Remove flag after 100% for 2 weeks | 3 | T-08 | 0.25 d |
Parallel tracks after T-02: frontend (T-06) and backend (T-04, T-07).

## Plans for coding agents

Give each task: goal, files/modules involved, the contract it must satisfy, tests that must pass, and what not to touch.
Independent tasks (different modules, shared contract) can run in parallel; tasks on the same files run sequentially.
Review each merged task against its done criteria before starting dependants.
