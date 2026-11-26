---
name: long-polling-to-websocket-migrator
description: "Migrate real-time features from polling or long-polling to WebSockets or Server-Sent Events without losing messages or users: measuring the current cost (requests, database reads, latency, bandwidth), choosing WebSockets vs SSE vs keeping polling, decoupling the event source (outbox/pub-sub instead of database polling), a transport-agnostic event contract with IDs and resume, running both transports side by side with a shared backend, client feature flags and gradual rollout, fallback for networks and proxies that block WebSockets, connection and capacity planning, load testing, cutover metrics and decommissioning. Reviews migration plans for big-bang switches, no fallback, duplicated business logic per transport, lost events during reconnects and missing capacity tests. Use when replacing polling or long-polling with push-based real-time delivery."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Long-Polling to WebSocket Migrator

Polling works until it doesn't. A million clients polling every five seconds is 200k requests per second, mostly
returning "nothing new", and every one of those requests queries the database. Moving to push (WebSockets or SSE) cuts
that by orders of magnitude, but a big-bang switch risks lost messages, clients behind proxies that block WebSockets, and
a reconnect storm on day one. This skill migrates incrementally: one event pipeline, two transports side by side, a
gradual rollout behind flags, and the old path removed only when the numbers say so.

## Trigger Conditions

Activate this skill when the user:
- Replaces polling or long-polling with WebSockets or SSE
- Has polling load dominating API traffic or database reads
- Plans the rollout, fallback and decommissioning of a real-time transport change

Target transports: [websocket-server-builder](../websocket-server-builder/SKILL.md), [server-sent-events-implementer](../server-sent-events-implementer/SKILL.md). Event publishing:
[outbox-pattern-implementer](../outbox-pattern-implementer/SKILL.md).

## Workflow

```
1. MEASURE   -> polling rps, empty-response share, DB reads per poll, p50/p99 delivery latency, bandwidth (references/migration-plan.md)
2. CHOOSE    -> SSE (server->client only) or WebSockets (bidirectional); keep polling where it's fine
3. EVENTS    -> publish changes once (outbox -> broker); stop database polling per client
4. CONTRACT  -> transport-agnostic event envelope with IDs; resume via last event ID on both transports
5. DUAL RUN  -> new transport + existing polling endpoint backed by the same event store
6. ROLLOUT   -> client flag: 1% -> 10% -> 50% -> 100%, by platform and version; automatic fallback to polling
7. VERIFY    -> delivery latency, message loss checks (sequence gaps), connection errors, server load (references/rollout-and-verification.md)
8. RETIRE    -> polling for old clients only; rate-limit it; remove when usage is negligible
```

## Choosing the Target

| Situation | Choose |
|-----------|--------|
| Server pushes updates, client sends normal HTTP requests | SSE |
| Frequent client-to-server messages, low latency both ways | WebSockets |
| Updates rarely (minutes), or clients can't keep connections (some IoT, batch) | Conditional polling (ETag/If-None-Match, longer intervals) |
| Mobile app in background | Push notifications + fetch on open |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| LM001 | high | Big-bang switch with no fallback or rollback flag |
| LM002 | high | Events can be lost during reconnects (no IDs/replay) |
| LM003 | medium | Business logic duplicated per transport instead of one event pipeline |
| LM004 | medium | New transport still polls the database per connection |
| LM005 | medium | No capacity/load test for connection counts and reconnect storms |
| LM006 | medium | No fallback for networks/proxies that block WebSockets |
| LM007 | low | Polling endpoint never retired or rate-limited for stragglers |

## Output

Current-state measurements, target design, event contract, dual-run architecture, rollout plan with flags and success
metrics, fallback behaviour, capacity plan and decommissioning steps.

## Additional Resources

| File | Content |
|------|---------|
| [migration-plan.md](references/migration-plan.md) | Measuring polling cost, event pipeline, contract, dual-run architecture, client abstraction, fallback |
| [rollout-and-verification.md](references/rollout-and-verification.md) | Rollout stages, metrics and gates, loss detection, load tests, rollback, retirement |
