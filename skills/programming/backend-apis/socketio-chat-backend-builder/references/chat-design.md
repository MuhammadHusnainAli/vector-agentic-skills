# Chat Design

## Schema (PostgreSQL)

```sql
CREATE TABLE conversations (id uuid PRIMARY KEY, kind text NOT NULL, last_seq bigint NOT NULL DEFAULT 0, created_at timestamptz DEFAULT now());
CREATE TABLE members (conversation_id uuid, user_id uuid, role text, last_read_seq bigint DEFAULT 0, muted bool DEFAULT false,
                      PRIMARY KEY (conversation_id, user_id));
CREATE INDEX ON members (user_id);
CREATE TABLE messages (
  conversation_id uuid NOT NULL, seq bigint NOT NULL, id uuid NOT NULL, sender_id uuid NOT NULL,
  client_message_id text NOT NULL, body text, attachments jsonb, edited_at timestamptz, deleted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (conversation_id, seq),
  UNIQUE (conversation_id, client_message_id)
);
```
Sequence assignment: `UPDATE conversations SET last_seq = last_seq + 1 WHERE id = $1 RETURNING last_seq` in the same
transaction as the insert (serialises per conversation, which is fine for chat volumes; very hot channels can use a
dedicated sequencer).

## Handlers

```ts
io.use(async (socket, next) => {
  const user = await verifyToken(socket.handshake.auth.token);
  if (!user) return next(new Error("unauthorized"));
  socket.data.userId = user.id; next();
});

io.on("connection", (socket) => {
  socket.join(`user:${socket.data.userId}`);

  socket.on("conversation:join", async ({ conversationId }, ack) => {
    if (!(await isMember(conversationId, socket.data.userId))) return ack({ ok: false, error: "forbidden" });
    socket.join(`conv:${conversationId}`);
    ack({ ok: true, lastSeq: await lastSeq(conversationId) });       // client fetches history via REST
  });

  socket.on("message:send", async (p, ack) => {
    if (!rateLimit.allow(socket.data.userId)) return ack({ ok: false, error: "rate_limited" });
    if (typeof p?.body !== "string" || p.body.length > 4000) return ack({ ok: false, error: "invalid" });
    if (!(await isMember(p.conversationId, socket.data.userId))) return ack({ ok: false, error: "forbidden" });
    const msg = await saveMessage({ ...p, senderId: socket.data.userId });   // idempotent on clientMessageId
    ack({ ok: true, message: msg });
    socket.to(`conv:${p.conversationId}`).emit("message:new", msg);
    await notifyOfflineMembers(msg);
  });

  socket.on("typing", ({ conversationId }) =>
    socket.volatile.to(`conv:${conversationId}`).emit("typing", { conversationId, userId: socket.data.userId }));
});
```

## Receipts and unread counts

- Read receipt: client emits `read {conversationId, seq}`; server updates `members.last_read_seq = greatest(...)` and emits
  to the conversation (throttled).
- Unread count = `conversations.last_seq - members.last_read_seq` (cheap; no per-message rows).
- Delivery receipts (per device) only if the product needs them; they multiply writes.

## Edits, deletes, attachments

- Edits/deletes are new events (`message:edited`, `message:deleted`) referencing the message; keep history for moderation.
- Attachments: client requests a signed upload URL (S3/GCS), uploads directly, then sends the message with the object key;
  scan files asynchronously.

## History

`GET /conversations/{id}/messages?before_seq=...&limit=50` (keyset on seq); clients load on open and on gap detection.

## Push notifications

For members without an active socket (track online status) or with the app in the background: enqueue a push job
(collapse multiple messages per conversation, respect mute settings, include no message content if privacy requires).
