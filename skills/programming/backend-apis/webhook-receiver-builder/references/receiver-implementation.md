# Receiver Implementation

## Raw body access

| Framework | How |
|-----------|-----|
| Express | `app.post("/webhooks/stripe", express.raw({ type: "application/json", limit: "1mb" }), handler)` (before any `express.json()`) |
| Fastify | `addContentTypeParser("application/json", { parseAs: "buffer" }, ...)` on the route, or `rawBody` plugin |
| Next.js route handler | `const raw = await req.text()` (don't call `req.json()` first) |
| FastAPI / Starlette | `raw = await request.body()` |
| Django | `request.body` (bytes); `@csrf_exempt` on the view |
| Flask | `request.get_data()` |
| Spring | `@RequestBody byte[] body` or `String` |
| Go | `io.ReadAll(http.MaxBytesReader(w, r.Body, 1<<20))` |
| Rails | `request.raw_post` |

## Event table

```sql
CREATE TABLE webhook_events (
  provider     text NOT NULL,
  event_id     text NOT NULL,
  event_type   text NOT NULL,
  account_id   text,
  payload      jsonb NOT NULL,
  received_at  timestamptz NOT NULL DEFAULT now(),
  processed_at timestamptz,
  attempts     int NOT NULL DEFAULT 0,
  last_error   text,
  PRIMARY KEY (provider, event_id)
);
```

## Handler (Express + Stripe)

```js
app.post("/webhooks/stripe", express.raw({ type: "application/json", limit: "1mb" }), async (req, res) => {
  let event;
  try {
    event = stripe.webhooks.constructEvent(req.body, req.headers["stripe-signature"], process.env.STRIPE_WEBHOOK_SECRET); // 300 s tolerance
  } catch {
    return res.status(400).send("invalid signature");
  }
  await db.tx(async (t) => {
    const inserted = await t.result(
      "INSERT INTO webhook_events (provider, event_id, event_type, account_id, payload) VALUES ('stripe',$1,$2,$3,$4) ON CONFLICT DO NOTHING",
      [event.id, event.type, event.account ?? null, event]);
    if (inserted.rowCount) await enqueue(t, "process_webhook", { provider: "stripe", eventId: event.id });
  });
  res.sendStatus(200);
});
```

## Worker

```python
def process_webhook(provider, event_id):
    ev = events.get(provider, event_id)
    if ev.processed_at: return
    handler = HANDLERS.get(ev.event_type)
    if handler is None:
        events.mark_processed(ev, note="ignored"); return
    handler(ev)                       # idempotent
    events.mark_processed(ev)
```

## Ordering strategies

| Strategy | When |
|----------|------|
| Re-fetch the object from the provider API, then apply its current state | Simple and robust (Stripe recommends it for critical state) |
| Compare a version/sequence/updated timestamp; ignore older events | Payload has a monotonic version |
| State machine transitions with guards | Domain events (`paid` only from `open`) |
| Thin events (`{type, id}`) by design | Your own outgoing webhooks: send IDs, let receivers fetch |

## Ignored and unknown events

Subscribe only to the event types you handle (provider dashboards/APIs allow filtering), and acknowledge any others with
200 so providers don't retry them.
