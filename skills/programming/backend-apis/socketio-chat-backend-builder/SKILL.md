---
name: socketio-chat-backend-builder
description: "Build chat backends on Socket.IO that are reliable and scale horizontally: data model for conversations, members, messages and read receipts, persisting messages before broadcasting, client-generated message IDs for idempotent sends and acks, ordering with per-conversation sequence numbers, rooms per conversation and per user, authentication middleware, authorization on join and send, typing indicators and presence with throttling, unread counts, delivery and read receipts, history pagination, message edits and deletes, attachments via signed uploads, moderation and rate limits, scaling with the Redis or sharded Redis adapter and sticky sessions, connection state recovery, and push notifications for offline users. Reviews chat backends for broadcasting before persisting, trusting client user IDs, joining rooms without authorization, no idempotency on resend, unbounded history loads and missing sticky sessions with polling. Use when building or reviewing a chat or messaging backend with Socket.IO."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Socket.IO Chat Backend Builder

Socket.IO makes the first chat demo a few lines of code: `socket.on("message", m => io.emit("message", m))`. A real
chat product needs messages that survive server restarts, appear exactly once in the right order, reach a user's
phone when they're offline, can't be sent into rooms the user doesn't belong to, and keep working across twenty server
nodes. This skill builds the chat backend with persistence first, idempotent sends, ordered sequences and authorization
on every join and send.

## Trigger Conditions

Activate this skill when the user:
- Builds a chat, messaging, support inbox or comment-stream backend with Socket.IO
- Scales a Socket.IO server across multiple nodes
- Has duplicate, lost or out-of-order messages, or users seeing rooms they shouldn't
- Adds typing indicators, presence, read receipts or push notifications

Raw WebSockets: [websocket-server-builder](../websocket-server-builder/SKILL.md). Presence at scale: [realtime-presence-system-designer](../realtime-presence-system-designer/SKILL.md). Rate limits:
[api-rate-limit-handler-writer](../api-rate-limit-handler-writer/SKILL.md).

## Message Flow

```
client: emit("message:send", {conversationId, clientMessageId, body}, ack)
server: 1. authorize (member of conversation? rate limit?)
        2. INSERT message (unique (conversation_id, client_message_id)) with next seq for the conversation
           - duplicate clientMessageId -> return the existing message (idempotent resend)
        3. ack({ok: true, message})                     -> sender replaces the pending bubble
        4. io.to(`conv:${conversationId}`).emit("message:new", message)
        5. enqueue push notifications for offline members
clients: order by seq; detect gaps (seq jumps) -> fetch missing via REST history
```

## Workflow

```
1. MODEL     -> conversations, members (role, last_read_seq), messages (seq, client_message_id) (references/chat-design.md)
2. AUTH      -> io.use() middleware verifies token; socket.data.userId from the token only
3. ROOMS     -> join conv:{id} only after a membership check; user:{id} room for per-user events
4. SEND      -> flow above: persist, ack, broadcast, push
5. EXTRAS    -> typing (volatile, throttled), receipts (last_read_seq), edits/deletes as events, attachments via signed URLs
6. SCALE     -> Redis/sharded adapter, sticky sessions if polling enabled, connection state recovery (references/socketio-scaling.md)
7. PROTECT   -> per-user send rate limits, message size limits, moderation hooks
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SC001 | high | Broadcast before the message is persisted (lost on crash, phantom messages) |
| SC002 | high | User ID taken from the client payload instead of the authenticated socket |
| SC003 | high | Joining rooms or sending without checking membership |
| SC004 | medium | No client message ID / idempotency: retries create duplicates |
| SC005 | medium | Ordering by timestamp only (clock skew, ties) instead of per-conversation sequence |
| SC006 | medium | Multiple nodes without an adapter, or long-polling without sticky sessions |
| SC007 | medium | History loaded unbounded on join |
| SC008 | low | Typing/presence events not throttled or sent as non-volatile |

## Output

Schema, server code (Node, TypeScript) with middleware, handlers and acks, REST endpoints for history, scaling
configuration, push notification flow, tests and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [chat-design.md](references/chat-design.md) | Schema, sequence numbers, handlers with acks, receipts, typing, edits, attachments, push, history |
| [socketio-scaling.md](references/socketio-scaling.md) | Adapters, sticky sessions, connection state recovery, emit patterns, limits, monitoring, load testing |
