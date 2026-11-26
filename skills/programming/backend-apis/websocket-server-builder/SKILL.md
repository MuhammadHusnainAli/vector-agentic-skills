---
name: websocket-server-builder
description: "Build WebSocket servers that hold millions of connections and recover from failures cleanly: protocol basics, authentication during the handshake (short-lived tokens, Origin checks), message envelopes with types, IDs and acknowledgements, heartbeats and dead-connection detection, backpressure and slow-consumer handling, horizontal scaling with a pub/sub backplane (Redis, NATS, Kafka) and topic sharding, sticky routing, graceful drain on deploys, reconnect with jittered backoff and resume from last-seen IDs, per-connection rate limits and size limits, OS and proxy tuning, and implementations in Node, Go, Python and Elixir. Ships ws_capacity.py, which turns connections, message rates, fan-out and payload size into node count, deliveries, bandwidth, backplane load, heartbeat traffic and reconnect-storm rates. Reviews servers for late auth, missing heartbeats, unbounded buffers and reconnect storms. Use when building or scaling real-time WebSocket backends."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# WebSocket Server Builder

A WebSocket server is easy to write and hard to run at scale. Every connection is long-lived state. A slow client's
unbounded send buffer can exhaust memory. A node failure or deploy sends a hundred thousand clients reconnecting in the
same second. A message published on one node has to reach subscribers on fifty others. This skill builds servers that
authenticate at the handshake, apply backpressure, fan out through a backplane, drain gracefully and survive reconnect
storms, and sizes the fleet with `scripts/ws_capacity.py`.

## Trigger Conditions

Activate this skill when the user:
- Builds a WebSocket server for chat, notifications, live updates, collaboration, games or trading
- Scales real-time connections beyond one node
- Has memory growth, dropped messages, reconnect storms or idle disconnects behind proxies
- Plans capacity for hundreds of thousands to millions of concurrent connections

One-way server push: [server-sent-events-implementer](../server-sent-events-implementer/SKILL.md). Socket.IO: [socketio-chat-backend-builder](../socketio-chat-backend-builder/SKILL.md). Presence:
[realtime-presence-system-designer](../realtime-presence-system-designer/SKILL.md). Migration from polling: [long-polling-to-websocket-migrator](../long-polling-to-websocket-migrator/SKILL.md).

## Workflow

```
1. SIZE      -> python scripts/ws_capacity.py --connections C --msgs-per-conn-min M --fanout F --msg-bytes B
2. AUTH      -> token in the first message or Sec-WebSocket-Protocol/query (short-lived ticket); Origin allow-list
3. PROTOCOL  -> envelope {type, id, topic, data}; acks for messages that matter; versioned (references/server-design.md)
4. LIVENESS  -> ping/pong every 20-30 s; close idle/dead connections; LB idle timeout above the ping interval
5. FLOW      -> bounded send queues; drop or disconnect slow consumers; per-connection rate and size limits
6. SCALE     -> stateless nodes + backplane (Redis pub/sub/Streams, NATS, Kafka); topic subscriptions per node
7. RECOVER   -> client reconnect with jitter; resume from last event ID; graceful drain on deploy (references/scaling-and-operations.md)
8. OBSERVE   -> connections per node, messages in/out, send-queue depth, disconnect reasons, reconnect rate
```

## Capacity Warnings (ws_capacity.py)

| Code | Meaning |
|------|---------|
| WC001 | Node failure causes a handshake storm on survivors |
| WC002 | Full reconnect exceeds handshake capacity |
| WC003 | Outbound bandwidth near NIC limits |
| WC004 | Very large fan-out per message |
| WC005 | Heartbeat interval too short at scale |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| WSV001 | high | Authentication after the connection is open, or long-lived tokens in URLs |
| WSV002 | high | Unbounded per-connection send buffers (slow consumers exhaust memory) |
| WSV003 | high | Connection/room state only in process memory with multiple nodes |
| WSV004 | medium | No heartbeats; dead connections linger; proxies cut idle connections |
| WSV005 | medium | Clients reconnect immediately without jitter (storms) |
| WSV006 | medium | No Origin check (cross-site WebSocket hijacking) |
| WSV007 | medium | Deploys kill connections abruptly instead of draining |
| WSV008 | low | No message size or rate limits per connection |

## Scripts

```bash
python scripts/ws_capacity.py --connections 2000000 --msgs-per-conn-min 2 --fanout 50 --msg-bytes 300 [--node-conns 200000] [--node-deliveries 300000] [--reconnect-window-s 30]
```
Exit codes: 0 plan, 1 plan with warnings, 2 bad arguments.

## Output

Server code for the stack, protocol spec, backplane design, client reconnect logic, deployment and tuning settings,
capacity plan and monitoring.

## Additional Resources

| File | Content |
|------|---------|
| [server-design.md](references/server-design.md) | Handshake auth, envelopes and acks, heartbeats, backpressure, limits, examples in Node, Go, Python, Elixir |
| [scaling-and-operations.md](references/scaling-and-operations.md) | Backplanes, topic sharding, sticky routing, drain, reconnect and resume, OS/LB tuning, monitoring |
