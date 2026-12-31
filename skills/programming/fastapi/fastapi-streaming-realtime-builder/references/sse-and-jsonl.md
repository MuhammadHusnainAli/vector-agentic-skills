# SSE, JSON Lines and Byte Streams in FastAPI 0.170

Verified wire output (FastAPI 0.170.8):

```text
GET /items (yield Item)               -> Content-Type: application/jsonl
                                         {"name":"a"}\n{"name":"b"}\n
POST /chat (EventSourceResponse)      -> Content-Type: text/event-stream; charset=utf-8
                                         Cache-Control: no-cache
                                         X-Accel-Buffering: no
                                         event: token\ndata: {"name":"x"}\nid: 1\n\n
```

## Server-Sent Events

```python
from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import APIRouter, Header, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}/events", response_class=EventSourceResponse)
async def job_events(
    job_id: str,
    request: Request,
    events: JobEventsDep,
    last_event_id: Annotated[str | None, Header()] = None,
) -> AsyncIterable[ServerSentEvent]:
    after = int(last_event_id) if last_event_id else 0
    async for seq, event in events.subscribe(job_id, after=after):   # replay, then live
        if await request.is_disconnected():
            break
        yield ServerSentEvent(data=event, event=event.kind, id=str(seq))
        if event.kind == "finished":
            break
```

`ServerSentEvent` fields:

| Field | Wire | Notes |
|-------|------|-------|
| `data` | `data: <json>` | Always JSON-encoded (strings get quotes); Pydantic models allowed |
| `raw_data` | `data: <text>` | No encoding; for `[DONE]`, HTML fragments, CSV lines. Exclusive with `data` |
| `event` | `event: name` | Browser listens with `addEventListener(name, ...)`; single line |
| `id` | `id: 42` | Sent back as `Last-Event-ID` on reconnect; single line |
| `retry` | `retry: 5000` | Reconnect delay in milliseconds |
| `comment` | `: text` | Ignored by clients; FastAPI already sends a ping comment every 15 s when idle |

Yielding plain Pydantic items (not `ServerSentEvent`) also works: each becomes a `data:` line.

SSE works with any method. `POST` is the usual choice for LLM chat (the prompt is a body). Browsers' `EventSource`
only does `GET`, so web clients use `fetch()` + a stream reader (or `@microsoft/fetch-event-source`) for POST.

### LLM token streaming

```python
@router.post("/completions", response_class=EventSourceResponse)
async def complete(body: ChatRequest, request: Request, client: AnthropicDep) -> AsyncIterable[ServerSentEvent]:
    try:
        async with client.messages.stream(model=settings.model, max_tokens=1024, messages=body.messages) as stream:
            async for text in stream.text_stream:
                yield ServerSentEvent(data={"text": text}, event="token")
            final = await stream.get_final_message()
            yield ServerSentEvent(data={"usage": final.usage.model_dump()}, event="usage")
    except UpstreamRateLimited:
        yield ServerSentEvent(data={"error": "rate_limited", "retry_after": 20}, event="error")
    yield ServerSentEvent(raw_data="[DONE]", event="done")
```

- The `async with` closes the upstream stream when the generator is cancelled (client disconnect), so you stop paying
  for tokens nobody reads.
- Once the first byte is sent the status code is fixed at 200. Report later failures as an `error` event.
- Validate input and check quota before the first `yield`, so those failures still return 4xx.
- Share one SDK client through a lifespan dependency: `Annotated[AsyncAnthropic, Depends(get_client, scope="lifespan")]`.

## JSON Lines

```python
@router.get("/orders/export")
async def export_orders(repo: OrderRepoDep) -> AsyncIterable[OrderOut]:
    async for row in repo.stream(batch_size=1000):
        yield OrderOut.model_validate(row)
```

- Declare the item type in the return annotation: OpenAPI documents it and Pydantic serializes each line.
- `def` generators (`Iterable[Item]`) run in a worker thread: right for sync database drivers.
- Clients read line by line (`httpx2`: `for line in response.iter_lines()`).

## Byte streams

```python
from fastapi.responses import StreamingResponse


class CSVStreamingResponse(StreamingResponse):
    media_type = "text/csv"


@router.get("/reports/{report_id}.csv", response_class=CSVStreamingResponse)
def download_report(report_id: str, repo: ReportRepoDep):
    yield b"id,total\n"
    for row in repo.rows(report_id):            # sync generator: runs in a thread
        yield f"{row.id},{row.total}\n".encode()
```

Set `Content-Disposition` via a `Response` parameter or a custom subclass when the browser should download a file.

## Dependency scope and streams

| Dependency | Scope | Effect on a stream |
|------------|-------|--------------------|
| `get_session` with `yield` | `"request"` (default) | Session open until the response finishes: the stream can query |
| `get_session` with `yield` | `"function"` | Closed after the endpoint returns, before streaming: queries fail inside the generator |
| HTTP client | `"lifespan"` | Shared per worker, opened at startup |

With `Depends(get_session, max_concurrency=10)`, a long stream holds its slot until it ends. Size the limit for the
number of concurrent streams, or give streaming routes a separate pool.

## Proxies and timeouts

| Hop | Setting |
|-----|---------|
| nginx | `proxy_buffering off;` (or rely on `X-Accel-Buffering: no`), `proxy_read_timeout 3600s;`, `proxy_http_version 1.1;` |
| Azure Container Apps / App Service | ~240 s idle timeout: the 15 s ping keeps it alive |
| AWS ALB | idle timeout default 60 s: raise it or ping more often |
| CDN (Front Door, CloudFront) | Disable caching and compression for `text/event-stream` |
| `GZipMiddleware` | Compresses and buffers; exclude streaming routes |
| Uvicorn / `fastapi run` | `--timeout-keep-alive` controls idle keep-alive between requests, not stream length |

## Testing streams

```python
def test_job_events_stream(client):
    with client.stream("GET", "/jobs/j1/events") as response:
        assert response.headers["content-type"].startswith("text/event-stream")
        lines = [line for line in response.iter_lines() if line]
    assert lines[0] == "event: started"
    assert lines[-1] == "data: [DONE]"


def test_export_jsonl(client):
    response = client.get("/orders/export")
    rows = [json.loads(line) for line in response.text.splitlines()]
    assert rows[0]["id"] == "ord_1"
```

Test the disconnect path by consuming only part of a stream and asserting the upstream mock saw `aclose()`.
