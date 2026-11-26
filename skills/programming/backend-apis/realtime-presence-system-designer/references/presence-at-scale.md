# Presence at Scale

## Capacity math

```
lease refresh writes/s   = online connections / heartbeat interval
status changes/s         = online users x changes per user per hour / 3600
deliveries/s             = status changes/s x average interested watchers per user
```
Example: 10M online users, 1.5 connections each, 30 s heartbeat, 4 changes per user per hour, 20 watchers online on
average:
- 15M / 30 = 500k lease refreshes/s (Redis Cluster: about 5-10 shards at 50-100k ops/s each, pipelined)
- 10M x 4 / 3600 = 11k status changes/s
- 11k x 20 = 222k presence deliveries/s

Cutting work: longer heartbeats (60 s) halve writes; coalescing windows cut deliveries; heartbeats can ride on existing
socket pings (no extra message) with the server refreshing leases in batches.

## Subscription-based fan-out

- Clients subscribe to presence of what's on screen (the visible contact list, the open document), not all contacts.
- Server keeps per-node subscriptions (`watch presence:user:{id}`) and forwards only changes for watched users.
- Unsubscribe when the view changes; cap subscriptions per connection (e.g. 500).

## Coalescing

Batch presence diffs per subscriber every 1-5 s (`{"online":[...],"offline":[...]}`); suppress online->offline->online
within the window. Users don't notice a few seconds of delay; the system notices 10x fewer messages.

## Large rooms

| Room size | Show |
|-----------|------|
| <= 50 | Full list with avatars, real-time join/leave |
| 50-5,000 | First N + count; diffs batched |
| > 5,000 (live streams, big channels) | Approximate count updated every few seconds; no per-user events |

Counts at extreme scale: per-node local counts aggregated periodically (sum of node counters) instead of a global sorted set.

## Multi-region

Keep presence regional (users connect to the nearest region); replicate aggregated user status across regions
asynchronously, or query the user's home region. Accept seconds of cross-region delay.

## Monitoring

Lease refresh rate, expired leases/s, status change rate, deliveries/s, subscription counts, coalescing ratio, ghost
detection (users online with no live connection), Redis latency.
