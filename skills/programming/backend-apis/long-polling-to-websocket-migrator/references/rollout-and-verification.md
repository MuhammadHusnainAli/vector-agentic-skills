# Rollout and Verification

## Stages

| Stage | Who | Gate to proceed |
|-------|-----|-----------------|
| Shadow | Internal users; new transport delivers but UI still uses polling; compare | Same events, lower latency, no gaps |
| 1% | Random users on supported platforms | Error rate and delivery latency within targets for 24-48 h |
| 10% | Expand by platform | Server capacity as predicted; fallback rate acceptable |
| 50% | | Load test results hold at real traffic |
| 100% | All supported clients | Polling traffic drops as expected |
| Retire | Old clients only on polling | Usage below threshold; deprecation notices |

Use a remote flag with per-user stickiness so users don't flip between transports.

## Metrics

| Metric | Target |
|--------|--------|
| Delivery latency (event created -> client received) p50/p99 | e.g. < 500 ms / < 2 s |
| Gap rate (sequence gaps detected by clients) | ~0 after resume |
| Connection success rate, fallback rate by network/platform | Watch for blocked networks |
| Reconnects per connection-hour | Stable, no storms |
| Server: connections per node, CPU, memory, backplane lag | Within capacity plan |
| Polling rps and DB reads | Dropping with rollout |

## Loss detection

Clients report gaps (sequence jumps per topic) with telemetry; server-side reconciliation compares events published vs
acked for sampled users during shadow mode.

## Load tests

- Ramp connections to the target plus headroom; simulate realistic event rates and fan-out.
- Kill a node: measure reconnect storm and recovery time.
- Rolling deploy under load: no gaps, controlled reconnect rate.
- Tools: k6 (WebSockets/SSE), Artillery, Tsung, custom Go clients for millions of connections.

## Rollback

The flag returns clients to polling instantly; the polling endpoint stays healthy throughout (it reads the same event
store), so rollback never loses events.

## Retirement

Announce deprecation for old app versions, force-upgrade prompts if needed, rate-limit the polling endpoint, then remove
it and its event-store reads once traffic is negligible.
