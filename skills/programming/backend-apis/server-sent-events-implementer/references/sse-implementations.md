# SSE Implementations

## Node (Express)

```js
app.get("/events", requireAuth, async (req, res) => {
  res.set({ "Content-Type": "text/event-stream", "Cache-Control": "no-cache", Connection: "keep-alive", "X-Accel-Buffering": "no" });
  res.flushHeaders();
  res.write("retry: 5000\n\n");
  const lastId = req.get("Last-Event-ID");
  for (const ev of await replaySince(req.user.id, lastId)) write(res, ev);        // resume
  const unsubscribe = bus.subscribe(`user:${req.user.id}`, (ev) => write(res, ev));
  const hb = setInterval(() => res.write(": hb\n\n"), 20_000);
  req.on("close", () => { clearInterval(hb); unsubscribe(); });
});
function write(res, ev) {
  if (res.writableLength > 1_000_000) return res.end();                            // slow consumer
  res.write(`id: ${ev.id}\nevent: ${ev.type}\ndata: ${JSON.stringify(ev.data)}\n\n`);
}
```
Exclude this route from compression middleware (or flush after each write).

## FastAPI / Starlette

```python
@app.get("/events")
async def events(request: Request, user=Depends(current_user)):
    async def gen():
        yield "retry: 5000\n\n"
        last = request.headers.get("last-event-id")
        async for ev in replay_since(user.id, last): yield fmt(ev)
        async with bus.subscribe(f"user:{user.id}") as sub:
            while not await request.is_disconnected():
                try:
                    ev = await asyncio.wait_for(sub.get(), timeout=20)
                    yield fmt(ev)
                except asyncio.TimeoutError:
                    yield ": hb\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
```
`sse-starlette`'s `EventSourceResponse` handles pings and disconnects.

## Go

```go
func events(w http.ResponseWriter, r *http.Request) {
    flusher, ok := w.(http.Flusher); if !ok { http.Error(w, "streaming unsupported", 500); return }
    h := w.Header(); h.Set("Content-Type", "text/event-stream"); h.Set("Cache-Control", "no-cache"); h.Set("X-Accel-Buffering", "no")
    ch := bus.Subscribe(userID(r)); defer bus.Unsubscribe(ch)
    tick := time.NewTicker(20 * time.Second); defer tick.Stop()
    for {
        select {
        case <-r.Context().Done(): return
        case ev := <-ch: fmt.Fprintf(w, "id: %s\nevent: %s\ndata: %s\n\n", ev.ID, ev.Type, ev.JSON); flusher.Flush()
        case <-tick.C: fmt.Fprint(w, ": hb\n\n"); flusher.Flush()
        }
    }
}
```
Use `http.ResponseController` to clear write deadlines for long-lived streams.

## Spring / .NET

Spring MVC `SseEmitter` (with a timeout and completion callbacks) or WebFlux `Flux<ServerSentEvent<T>>`;
ASP.NET Core: write to `Response.Body` with `text/event-stream` and `await Response.Body.FlushAsync()`, or
`TypedResults.ServerSentEvents` in .NET 10.

## Clients

- Browser `EventSource` (auto-reconnect, sends `Last-Event-ID`, cookies with `withCredentials`), but no custom headers.
- For Authorization headers or POST bodies (LLM prompts): `fetch` + `ReadableStream` parsing (`@microsoft/fetch-event-source`,
  `eventsource-parser`), with your own reconnect/backoff.

## LLM token streaming

Stream tokens as events (`event: token`, `data: {"t":"Hel"}`), finish with `event: done` including usage; send errors as
`event: error`. Cancel the upstream model request when the client disconnects (saves cost).

## Proxy settings

| Component | Setting |
|-----------|---------|
| nginx | `proxy_buffering off; proxy_cache off; proxy_read_timeout 3600s; proxy_http_version 1.1;` (or honour `X-Accel-Buffering: no`) |
| AWS ALB | Idle timeout above the heartbeat interval |
| Cloudflare | Streams pass through; avoid response transformations that buffer |
| Compression | Disable for `text/event-stream` or flush per event |
