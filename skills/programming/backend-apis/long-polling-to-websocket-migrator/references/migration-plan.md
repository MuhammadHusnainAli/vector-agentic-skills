# Migration Plan

## Measure the current cost

```
polling rps        = active clients / poll interval            1,000,000 / 5 s = 200,000 req/s
empty share        = polls returning no changes                often 95-99%
DB reads/s         = polling rps x queries per poll
avg delivery delay = interval / 2 (+ processing)               ~2.5 s at a 5 s interval
```
Long-polling holds requests open (fewer empty responses) but still creates a request per event per client and suffers
from timeouts, re-request gaps and proxy limits.

Push estimate: the same clients over WebSockets/SSE need connections (see websocket-server-builder `ws_capacity.py`)
plus deliveries only when something changes.

## One event pipeline

```
writes -> outbox -> broker (Kafka/NATS/Redis Streams) -> real-time nodes -> connections
                                                     \-> event store (recent events per user/topic) <- polling endpoint
```
Both transports read the same events: the polling endpoint becomes `GET /events?after=<id>` over the event store,
replacing ad-hoc database polling. Business logic lives in producers, not in transport code.

## Event contract

```json
{"id": "01JD9...", "seq": 4211, "topic": "user:42", "type": "order.updated", "ts": "2026-11-27T10:00:00Z", "data": {...}}
```
- `id`/`seq` let any transport resume (`Last-Event-ID`, `after=` query, or `resume` message).
- Same JSON over SSE, WebSocket and polling responses.

## Client abstraction

```ts
interface RealtimeClient { subscribe(topic: string, handler: (ev: Event) => void): Unsubscribe }
// implementations: WebSocketClient, SseClient, PollingClient; factory picks by feature flag and capability
```
The app codes against the interface; the transport is a configuration decision.

## Fallback

- WebSocket fails to connect (blocked by proxy/firewall) or drops repeatedly -> fall back to SSE or polling
  automatically; report the fallback reason (telemetry).
- SSE over HTTP/2 works through most corporate proxies that block WebSockets.
- Keep polling interval adaptive (back off when idle, speed up after user activity) for fallback clients.

## Old clients

Mobile and desktop apps update slowly: keep the polling endpoint for old versions, served from the event store with ETag
support and strict rate limits, until their usage is negligible.
