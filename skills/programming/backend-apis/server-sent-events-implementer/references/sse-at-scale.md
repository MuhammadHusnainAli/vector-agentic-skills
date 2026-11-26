# SSE at Scale

## Replay buffer

- Keep recent events per stream in Redis Streams (`XADD user:42 MAXLEN ~ 1000 * ...`); stream entry IDs double as SSE
  event IDs.
- On reconnect, `XRANGE user:42 (<Last-Event-ID> +` replays what was missed; if the ID is older than the buffer, send an
  `event: resync` telling the client to reload state via the REST API.

## Backplane and fan-out

- Never have each open stream poll the database. Publish domain events once (from the outbox) to a backplane (Redis
  pub/sub/Streams, NATS, Kafka); each node subscribes to topics for its connected clients and fans out in memory.
- Shared topics (dashboards, public feeds): one subscription per node, fan-out to all local clients; coalesce rapid
  updates (send the latest state every 250 ms instead of every change).

## Connections

- HTTP/1.1 browsers allow about 6 connections per origin: multiple tabs with SSE starve other requests. Use HTTP/2 (100+
  multiplexed streams per connection) or share one stream across tabs (BroadcastChannel / SharedWorker).
- Each stream holds a connection and memory on the server: async frameworks (Node, Go, asyncio, Netty) handle 100k+ per
  node; thread-per-request servers don't.
- Size nodes like WebSocket nodes (see websocket-server-builder `ws_capacity.py`): connections, memory, deliveries,
  bandwidth, reconnect storms.

## Timeouts

| Layer | Requirement |
|-------|-------------|
| App server | No request timeout on the stream route (or very long) |
| Reverse proxy / LB | Idle/read timeout above the heartbeat interval |
| CDN | Supports streaming; some impose maximum response durations: rotate streams (`retry` + server-closed after N minutes) |
| Serverless | Function duration limits: prefer dedicated streaming services or response streaming features |

## Shutdown

On deploy: stop accepting new streams, send an `event: reconnect` (or just close) to existing clients in batches with
jitter; clients reconnect to other nodes with Last-Event-ID, losing nothing.

## Monitoring

Open streams per node, events sent/s, replay requests and resync rate, send queue drops, disconnect causes, heartbeat
failures.
