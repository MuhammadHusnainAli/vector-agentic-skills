# Socket.IO Scaling

## Adapters

| Adapter | Use |
|---------|-----|
| `@socket.io/redis-adapter` (pub/sub) | Default multi-node setup |
| Redis sharded adapter (`createShardedAdapter`, Redis 7 sharded pub/sub) | Many rooms and high volume across a Redis Cluster |
| `@socket.io/redis-streams-adapter` | Survives temporary Redis disconnects; works with connection state recovery |
| Postgres / MongoDB adapters | When Redis isn't available |

Emits to rooms are published through the adapter so every node delivers to its local sockets.

## Sticky sessions

Required when the HTTP long-polling transport is enabled (the handshake and subsequent polls must hit the same node):
cookie-based stickiness at the load balancer or `@socket.io/sticky` with Node cluster. Alternative: clients use
`transports: ["websocket"]` only (no polling fallback), removing the need for stickiness.

## Connection state recovery

```ts
const io = new Server(httpServer, { connectionStateRecovery: { maxDisconnectionDuration: 2 * 60 * 1000, skipMiddlewares: true } });
```
Short disconnects restore rooms and missed packets (adapter support required). Still keep seq-based gap detection for
longer outages.

## Emit patterns

| Pattern | Cost |
|---------|------|
| `io.to(room).emit` | One adapter publish, local fan-out per node |
| Loop over users emitting individually | N publishes: avoid |
| `socket.volatile.emit` | Dropped if the client isn't ready: right for typing, cursor positions |
| `io.local.emit` | Only this node |
| Server-side emits from workers | `@socket.io/redis-emitter` from non-Socket.IO processes |

## Limits and hygiene

- `maxHttpBufferSize` (default 1 MB) lowered to your largest legitimate message.
- `pingInterval`/`pingTimeout` (defaults 25 s / 20 s) aligned with load balancer idle timeouts.
- Per-user/per-IP connection limits; event rate limits per socket.
- Clean up per-socket listeners and timers on disconnect.

## Monitoring

Connected sockets per node, rooms count, events in/out per type, ack latency, adapter publish rate and Redis load,
disconnect reasons, recovery success rate.

## Load testing

Artillery with the Socket.IO engine or k6 + xk6-socketio: simulate connect bursts, conversations with realistic members
and message rates, measure ack latency p99 and node CPU; test node failure and rolling deploys.
