---
name: realtime-presence-system-designer
description: "Design presence systems (online/away/offline, 'who is viewing this document', active in channel, last seen) that stay accurate and cheap at millions of users: presence as leases with heartbeats and TTLs rather than connect/disconnect events, multiple devices and tabs per user, grace periods to avoid flapping, aggregation per user, per-room membership presence, storage in Redis (sorted sets with expiry scores, hashes, keyspace notifications) or CRDT-based distributed presence (Phoenix Presence), fan-out only to interested subscribers, coalescing and batching updates, large rooms with counts instead of lists, privacy controls (invisible mode, last-seen visibility), and capacity math for heartbeat writes and fan-out. Reviews designs for presence driven only by disconnect events, broadcasting every change to everyone, per-heartbeat fan-out, no multi-device handling and lists for huge rooms. Use when adding online status, typing or viewer indicators, or scaling an existing presence feature."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Real-Time Presence System Designer

Presence looks like a boolean and behaves like a distributed systems problem. Connections drop without a disconnect
event, so presence driven by events shows ghosts who are "online" forever. Users have three devices and five tabs. Mobile
networks flap every few seconds. Broadcasting every status change to every contact is O(users × contacts) and grows
faster than the user base. This skill designs presence as expiring leases, aggregated per user, delivered only to the
people who are looking, with update rates that stay bounded at scale.

## Trigger Conditions

Activate this skill when the user:
- Adds online/offline status, last seen, "who's here" avatars, viewer counts or typing indicators
- Has ghost-online users, flapping status or presence traffic overwhelming the system
- Scales presence to large rooms or millions of users

Transport: [websocket-server-builder](../websocket-server-builder/SKILL.md), [socketio-chat-backend-builder](../socketio-chat-backend-builder/SKILL.md). Caching/Redis sizing: [redis-cache-strategy-designer](../redis-cache-strategy-designer/SKILL.md).

## Model

```
connection lease:   presence:conn:{connId} -> {userId, device, room?}   expires in 2 x heartbeat interval
user status:        derived = online if any lease alive; away if all leases idle > N min; offline after grace period
room presence:      ZSET room:{id}:present  member=userId  score=lease expiry (ms)   -> ZRANGEBYSCORE now +inf
subscribers:        only users currently viewing a contact list / room receive updates
```

## Workflow

```
1. SEMANTICS -> states (online, away, offline, invisible), what "online" means per product, privacy rules
2. LEASES    -> heartbeat every 20-30 s refreshes a TTL; expiry = offline (no reliance on disconnect events)
3. AGGREGATE -> per user across devices/tabs; grace period (e.g. 30-60 s) before announcing offline
4. ROOMS     -> sorted sets with expiry scores; counts for big rooms, lists for small ones (references/presence-design.md)
5. FAN-OUT   -> publish only state changes, only to interested subscribers; coalesce per 1-5 s windows
6. CAPACITY  -> heartbeat writes/s and update deliveries/s at peak (references/presence-at-scale.md)
7. PRIVACY   -> invisible mode, last-seen visibility, no presence for blocked users
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| PR001 | high | Presence set on connect and cleared only on disconnect events (ghosts after crashes) |
| PR002 | high | Every change broadcast to all users or all contacts regardless of who is watching |
| PR003 | medium | Each heartbeat triggers a fan-out (should only refresh the lease) |
| PR004 | medium | Multi-device/tab not aggregated (status flips when one tab closes) |
| PR005 | medium | No grace period: flapping on mobile networks |
| PR006 | medium | Full member lists sent for rooms with thousands of people |
| PR007 | low | No privacy controls (invisible, last-seen visibility) |

## Output

Presence semantics, data model and Redis commands (or CRDT setup), heartbeat and expiry settings, fan-out design,
capacity numbers, privacy rules and monitoring.

## Additional Resources

| File | Content |
|------|---------|
| [presence-design.md](references/presence-design.md) | Leases, aggregation, grace periods, Redis structures and scripts, room presence, typing indicators, Phoenix Presence |
| [presence-at-scale.md](references/presence-at-scale.md) | Capacity math, subscription-based fan-out, coalescing, large rooms, multi-region, monitoring |
