# Scaling and Operations

## Backplane

| Option | Fits | Notes |
|--------|------|-------|
| Redis pub/sub | Moderate scale, fire-and-forget | No persistence; messages missed during disconnects |
| Redis Streams | Resume needed | Consumer reads from last ID; trim by length/time |
| NATS / NATS JetStream | High fan-out, low latency, subject wildcards | JetStream for persistence |
| Kafka | Durable event streams feeding real-time nodes | Higher latency; great for replay |
| Managed (AWS API Gateway WebSocket, Azure Web PubSub, Ably, Pusher) | Offload connection handling | Cost per message/connection |

Each node subscribes only to topics its connections need (`room:42`); publish once per message, the backplane delivers to
interested nodes, each node fans out locally. Shard huge topics (`room:42:shard3`) to spread load.

## Routing

- No sticky sessions needed for WebSocket after upgrade (the connection stays on one node). Sticky routing matters for
  Socket.IO's HTTP long-polling fallback.
- Keep a connection registry (user -> node) in Redis only if you need targeted delivery without topics; otherwise use
  per-user topics (`user:123`).

## Deploys and drain

1. Mark the node draining (stop accepting new connections; health check fails for new traffic).
2. Send a "reconnect" control message to clients, spread over minutes (batches with jitter).
3. Close remaining connections with code 1001 (going away) after the drain period.
Kubernetes: `preStop` hook + long `terminationGracePeriodSeconds`; surge capacity during rollout.

## Client reconnect and resume

- Exponential backoff with full jitter (e.g. 1 s base, cap 30 s); reset after a stable connection.
- On reconnect send `lastEventId`; server replays missed events from a stream/buffer (or tells the client to resync via
  REST when the gap is too large).
- Sequence numbers per topic detect gaps.

## OS and proxy tuning

| Setting | Value |
|---------|-------|
| File descriptors (`ulimit -n`, systemd `LimitNOFILE`) | Above max connections per node + margin |
| `net.ipv4.ip_local_port_range` / multiple LB IPs | Proxy -> backend connections (each proxy-backend pair limited by ephemeral ports) |
| `net.core.somaxconn`, backlog | High for reconnect bursts |
| TCP keepalive | Complement app heartbeats behind NATs |
| LB idle timeout | Above heartbeat interval (e.g. 120-3600 s) |
| TLS | Terminate at a capable LB/edge; session resumption reduces reconnect cost |

## Monitoring

| Metric | Watch |
|--------|-------|
| Connections per node, connects/disconnects per second | Imbalance, storms |
| Disconnect reasons (close codes) | Slow consumers, auth expiry, server errors |
| Messages in/out, backplane lag | Throughput, delays |
| Send queue depth, dropped messages | Backpressure |
| Handshake latency and failures | Auth/TLS problems |
| Event loop lag / GC pauses | Node health |
