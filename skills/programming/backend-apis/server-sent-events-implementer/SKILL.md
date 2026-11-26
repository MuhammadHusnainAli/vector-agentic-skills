---
name: server-sent-events-implementer
description: "Implement Server-Sent Events for one-way real-time streams (notifications, live feeds, progress, dashboards, LLM token streaming) over plain HTTP: when SSE beats WebSockets and polling, the text/event-stream format (event, data, id, retry), Last-Event-ID resume with a replay buffer, heartbeats as comments, headers that defeat proxy buffering, HTTP/2 to avoid the six-connection limit, authentication with cookies or fetch-based clients, backpressure and slow clients, scaling with a pub/sub backplane, load balancer and CDN timeouts, graceful shutdown, and code for Node, Python (FastAPI/Starlette), Go, Java (Spring) and .NET, plus browser EventSource and fetch-stream clients. Reviews implementations for buffered responses, no heartbeats, no event IDs or resume, missing X-Accel-Buffering, HTTP/1.1 connection exhaustion and per-request database polling loops. Use when streaming server updates or LLM output to browsers or clients."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Server-Sent Events Implementer

When updates only flow from server to client (notifications, a progress bar, a live score, an LLM writing its answer),
Server-Sent Events are simpler than WebSockets. They run over normal HTTP, work with existing auth, proxies and HTTP/2,
and the browser reconnects automatically with the last event ID. The failure modes are mostly infrastructure: a proxy
that buffers the response so nothing arrives until it ends, an idle timeout that cuts the stream, or HTTP/1.1's limit of
six connections per domain. This skill implements SSE that actually streams, resumes and scales.

## Trigger Conditions

Activate this skill when the user:
- Streams updates or LLM tokens from server to browser or app
- Chooses between SSE, WebSockets and polling
- Has SSE streams that arrive all at once, disconnect after 60 s, or hit connection limits
- Scales SSE across many nodes

Bidirectional real time: [websocket-server-builder](../websocket-server-builder/SKILL.md). Migrating from polling: [long-polling-to-websocket-migrator](../long-polling-to-websocket-migrator/SKILL.md).

## SSE vs Alternatives

| Need | Choose |
|------|--------|
| Server -> client only, browser clients, HTTP infrastructure | SSE |
| Bidirectional, low-latency client messages (chat typing, games, collaboration) | WebSockets |
| Rare updates (minutes) or clients that can't hold connections | Polling with ETag |
| Mobile push when the app is closed | Platform push notifications |

## Wire Format

```
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
X-Accel-Buffering: no

retry: 5000

id: 1042
event: order.updated
data: {"orderId":"ord_1","status":"shipped"}

: heartbeat

```
Each event ends with a blank line; multi-line data uses several `data:` lines; comments (`:`) keep the connection alive.

## Workflow

```
1. STREAM    -> endpoint returning text/event-stream; flush after every event (references/sse-implementations.md)
2. IDS       -> monotonic event IDs per stream; replay buffer (Redis Streams) for Last-Event-ID resume
3. ALIVE     -> heartbeat comment every 15-30 s; retry hint; LB/proxy timeouts above it
4. PROXIES   -> disable buffering (X-Accel-Buffering, nginx proxy_buffering off), no compression buffering
5. HTTP/2    -> serve over HTTP/2 so many streams share one connection
6. AUTH      -> same-site cookies with EventSource, or fetch-based clients with Authorization headers
7. SCALE     -> backplane pub/sub; per-node fan-out; bounded queues per client (references/sse-at-scale.md)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SE001 | high | Response buffered (framework, compression or proxy) so events arrive late or all at once |
| SE002 | high | Each open stream polls the database in a loop (N clients = N pollers) |
| SE003 | medium | No heartbeats; idle timeouts cut streams |
| SE004 | medium | No event IDs or replay: reconnecting clients miss events |
| SE005 | medium | HTTP/1.1 with several streams per page (6-connection limit) |
| SE006 | medium | Unbounded per-client queues (slow clients) |
| SE007 | low | No `retry:` hint or client backoff |

## Output

Endpoint code for the stack, proxy/LB configuration, client code, replay design, backplane wiring and monitoring.

## Additional Resources

| File | Content |
|------|---------|
| [sse-implementations.md](references/sse-implementations.md) | Server code (Node, FastAPI, Go, Spring, .NET), clients (EventSource, fetch streams), LLM streaming, proxy settings |
| [sse-at-scale.md](references/sse-at-scale.md) | Replay buffers, backplanes, connection limits, timeouts, CDNs, shutdown, monitoring |
