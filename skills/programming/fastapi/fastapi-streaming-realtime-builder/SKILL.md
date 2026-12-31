---
name: fastapi-streaming-realtime-builder
description: "Build streaming and realtime endpoints in FastAPI 0.170+: Server-Sent Events with fastapi.sse.EventSourceResponse and ServerSentEvent (keep-alive pings, Last-Event-ID resume, raw_data sentinels), JSON Lines by yielding typed Pydantic items, byte streams with StreamingResponse, LLM token streaming, WebSockets with security dependencies, close codes, heartbeats, backpressure and Redis fan-out across workers, and BackgroundTasks versus real job queues. Handles client disconnects, proxy buffering and timeouts, and the dependency scope a stream needs to keep its database session. Reviews code for hand-built 'data:' frames, blocking calls inside async generators, infinite loops that never notice a disconnect, sessions released before the stream reads from them and WebSocket loops without WebSocketDisconnect handling. Use when streaming responses, progress or AI tokens from FastAPI, adding SSE or WebSockets, or debugging streams that hang, buffer or leak."
metadata:
  category: programming
  subcategory: fastapi
  version: "1.0.0"
---

# FastAPI Streaming and Realtime Builder

FastAPI now has first-class streaming. Since 0.134 a path operation that `yield`s typed items streams JSON Lines.
Since 0.135 `response_class=EventSourceResponse` turns yielded items into Server-Sent Events, with keep-alive pings,
`Cache-Control: no-cache` and `X-Accel-Buffering: no` built in. Old code that hand-formats `f"data: {json}\n\n"`
strings into a `StreamingResponse` misses all of that. It also tends to break on multi-line payloads, buffers behind
nginx, and keeps generating tokens long after the browser tab closed. This skill picks the right transport, writes
streams that stop when the client leaves, and keeps resources (DB sessions, upstream LLM calls) alive exactly as long
as the stream needs them.

## Trigger Conditions

Activate this skill when the user:
- Streams LLM tokens, progress, logs, search results or large exports from FastAPI
- Adds SSE, JSON Lines (NDJSON), chunked downloads or WebSockets
- Uses `StreamingResponse`, `EventSourceResponse`, `sse-starlette`, `BackgroundTasks` or `WebSocket`
- Has streams that arrive all at once (buffering), never end, leak connections, or fail after a proxy timeout
- Needs realtime fan-out across several workers or instances

General SSE and WebSocket design (protocol level, scaling): [server-sent-events-implementer](../../backend-apis/server-sent-events-implementer/SKILL.md),
[websocket-server-builder](../../backend-apis/websocket-server-builder/SKILL.md). Async pitfalls:
[python-asyncio-pattern-advisor](../../python/python-asyncio-pattern-advisor/SKILL.md).

## Choose the Transport

| Need | Use | FastAPI API |
|------|-----|-------------|
| Server -> browser events, auto-reconnect, LLM tokens to a web UI | SSE | `response_class=EventSourceResponse`, yield items or `ServerSentEvent` |
| Server -> program, one JSON object per line (exports, batch results, LLM tokens to a backend) | JSON Lines | return type `AsyncIterable[Item]` and `yield item` |
| Files, images, CSV, proxied bytes | Byte stream | `response_class=StreamingResponse` (or subclass with `media_type`) and `yield` chunks |
| Two-way, low latency (chat, collaborative editing, games) | WebSocket | `@app.websocket("/ws")` |
| Work that outlives the request (emails, reports, video) | Job queue | Celery / ARQ / Azure Service Bus; return 202 + status URL |
| Tiny fire-and-forget after the response (cache warm, audit log) | `BackgroundTasks` | `background_tasks.add_task(fn, id)` |

```python
from collections.abc import AsyncIterable

from fastapi import APIRouter, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel

router = APIRouter(prefix="/chat", tags=["chat"])


class Token(BaseModel):
    text: str


@router.post("/completions", response_class=EventSourceResponse)
async def stream_completion(body: ChatRequest, request: Request, llm: LLMDep) -> AsyncIterable[ServerSentEvent]:
    async with llm.stream(body.messages) as upstream:       # closed when the client disconnects
        async for chunk in upstream:
            if await request.is_disconnected():
                break
            yield ServerSentEvent(data=Token(text=chunk.text), event="token")
    yield ServerSentEvent(raw_data="[DONE]", event="done")
```

JSON Lines needs no response class:

```python
@router.get("/orders/export")
async def export_orders(repo: OrderRepoDep) -> AsyncIterable[OrderOut]:
    async for order in repo.iter_all(batch_size=500):
        yield order            # Pydantic serializes each line (Rust); media type application/jsonl
```

## Rules

1. **Never hand-frame SSE.** `ServerSentEvent(data=..., event=..., id=..., retry=...)` encodes JSON and splits lines
   correctly; `raw_data=` sends text untouched; `comment=` for pings (FastAPI already pings every 15 s).
2. **Stop on disconnect.** Cancellation reaches the generator when the client goes away during a send. Loops that
   wait on something else (a queue, `asyncio.sleep`, an upstream) should also check `await request.is_disconnected()`
   and use `async with` / `try/finally` so upstream calls are closed.
3. **No blocking calls in async generators.** `time.sleep`, `requests`, sync DB drivers freeze every connection on
   the worker. Use `def` generators (run in a thread) or async libraries.
4. **Keep the resources the stream reads.** Dependencies with `yield` default to `scope="request"`, which cleans up
   after the response is sent, so the session lives through the stream. `scope="function"` releases it before the
   first byte: only use it when the stream does not touch the session.
5. **Resume with `Last-Event-ID`.** Give events monotonic `id`s and read `last_event_id: Annotated[str | None, Header()] = None`.
6. **Disable buffering and raise timeouts on every hop.** nginx `proxy_buffering off` (FastAPI sends
   `X-Accel-Buffering: no`), load balancer idle timeout above the ping interval, `--timeout-keep-alive` if needed.
   Azure App Service and Container Apps ingress have their own idle timeouts (~240 s); pings keep them open.
7. **WebSockets: authenticate before `accept()`** (security dependencies work on WebSockets since FastAPI 0.144),
   close with meaningful codes (1008 policy violation, 1011 server error, 4000-4999 app codes), handle
   `WebSocketDisconnect`, send heartbeats, bound per-connection send queues.
8. **Fan-out across workers** needs a broker (Redis pub/sub or streams, Azure Web PubSub). In-memory connection sets only
   see clients on the same process.
9. **BackgroundTasks run in the same process after the response.** Pass IDs, open new sessions inside the task, and
   use a queue for anything slow, retried or important.

## Workflow

```
1. SHAPE      -> pick SSE / JSON Lines / bytes / WebSocket / queue with the table above
2. TYPES      -> declare yielded item types (Pydantic) so FastAPI documents and serializes them
3. LIFECYCLE  -> async with / try-finally for upstreams; disconnect checks in waiting loops; dependency scope
4. RESUME     -> event ids + Last-Event-ID (SSE) or sequence numbers (WebSocket)
5. SCALE      -> broker for fan-out, per-connection limits, proxy and LB timeouts, connection caps per worker
6. TEST       -> TestClient stream=True / websocket_connect; disconnect and slow-consumer cases
7. AUDIT      -> python scripts/stream_audit.py src/app/
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| FSR001 | medium | Hand-framed `data:` strings yielded into a `StreamingResponse`: use `EventSourceResponse` |
| FSR002 | medium | `StreamingResponse(..., media_type="text/event-stream")`: no pings, no buffering header, manual framing |
| FSR003 | high | Blocking call (`time.sleep`, `requests.*`, `urllib`, sync DB) inside an async generator or async streaming endpoint |
| FSR004 | medium | `while True` loop in a streaming endpoint without a disconnect check or break |
| FSR005 | high | Streaming endpoint uses a dependency declared with `scope="function"`: resource released before the stream reads it |
| FSR006 | high | WebSocket receive loop without `WebSocketDisconnect` handling |
| FSR007 | low | `BackgroundTasks` task receives a request-scoped session or ORM object instead of an ID |

## Output

Transport choice, endpoint code with typed items, disconnect and cleanup handling, dependency scopes, proxy and
timeout settings, scaling plan for fan-out, tests, and audit findings.

## Scripts

```bash
python scripts/stream_audit.py src/app/            # findings as text, exit 1 on high/medium
python scripts/stream_audit.py src/app/ --json
```

`scripts/stream_audit.py` parses the code (no imports run) and flags the review codes above.

## Additional Resources

| File | Content |
|------|---------|
| [sse-and-jsonl.md](references/sse-and-jsonl.md) | SSE and JSON Lines patterns: events, resume, POST streams, LLM proxying, byte streams, proxies, tests |
| [websockets-and-background.md](references/websockets-and-background.md) | WebSocket auth, protocol, heartbeats, backpressure, Redis fan-out, BackgroundTasks vs queues, tests |
