# Presence Design

## Leases and heartbeats

- Each connection sends (or the server records) a heartbeat every H seconds (20-30 s); the lease TTL is about 2H.
- Missing two heartbeats -> lease expires -> connection considered gone, whether or not a disconnect event arrived.
- Disconnect events still help: remove the lease immediately when they do arrive, then apply the grace period before
  announcing offline.

## Per-user aggregation (Redis)

```
SADD  presence:user:{u}:conns {connId}                 ; plus SET presence:conn:{connId} {device,idle} EX 60
on heartbeat:  SET presence:conn:{connId} ... EX 60  (no fan-out)
status(u):     any live conn in the set -> online (away if all report idle) ; prune dead conn IDs lazily
```
Lua script on heartbeat/disconnect computes the user's aggregate state and returns whether it changed; only changes are
published (`PUBLISH presence:changes {user, state}`).

## Grace period

When the last lease expires, schedule an offline announcement after G seconds (30-60 s); a reconnect within G cancels it.
Prevents flapping on network switches and page reloads.

## Room presence (who's viewing)

```
ZADD room:{id}:present {expiry_ms} {userId}            ; on join and each heartbeat
ZREMRANGEBYSCORE room:{id}:present -inf {now_ms}       ; prune expired (periodically or on read)
ZRANGEBYSCORE room:{id}:present {now_ms} +inf LIMIT 0 50   ; first 50 present
ZCOUNT room:{id}:present {now_ms} +inf                  ; count
```
Emit join/leave diffs to the room's subscribers, batched.

## Typing indicators

Ephemeral: client sends "typing" at most every 3 s while typing; server relays as a volatile event with an implicit
expiry (clients hide after ~5 s without a refresh). Never persist; never fan out beyond the conversation.

## Last seen

Write `last_seen_at` when a user goes offline (after the grace period), not on every heartbeat. Respect visibility settings.

## Phoenix Presence (CRDT)

Phoenix.Presence replicates presence across nodes with a CRDT (no central store), tracks multiple metadata entries per
user (devices), and sends join/leave diffs automatically: a strong option when using Elixir.

## States

| State | Rule |
|-------|------|
| online | At least one active lease, recent activity |
| away / idle | All leases report no input for N minutes (client-side idle detection) |
| offline | No lease after the grace period |
| invisible | Leases exist but status reported as offline to others |
| do not disturb | User-set; affects notifications, not presence data |
