# WebSockets and Background Work in FastAPI

## A production WebSocket endpoint

```python
import asyncio
import contextlib
from typing import Annotated

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, WebSocketException, status
from pydantic import BaseModel, ValidationError

router = APIRouter()


class ClientMessage(BaseModel):
    type: str
    room: str
    text: str | None = None


async def ws_user(websocket: WebSocket, token: Annotated[str | None, Query()] = None) -> User:
    user = await verify_token(token) if token else None
    if user is None:
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION, reason="invalid token")
    return user


WsUserDep = Annotated[User, Depends(ws_user)]


@router.websocket("/ws")
async def chat(websocket: WebSocket, user: WsUserDep, hub: HubDep):
    await websocket.accept()
    outbox: asyncio.Queue[str] = asyncio.Queue(maxsize=100)      # bounded: slow clients get dropped, not buffered forever
    conn = hub.register(user.id, outbox)
    sender = asyncio.create_task(_send_loop(websocket, outbox))
    try:
        while True:
            raw = await asyncio.wait_for(websocket.receive_text(), timeout=60)   # client pings at least every 30 s
            try:
                msg = ClientMessage.model_validate_json(raw)
            except ValidationError:
                await websocket.send_json({"type": "error", "error": "invalid message"})
                continue
            await hub.publish(msg.room, user, msg)
    except (WebSocketDisconnect, TimeoutError):
        pass
    finally:
        sender.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await sender
        hub.unregister(conn)


async def _send_loop(websocket: WebSocket, outbox: asyncio.Queue[str]) -> None:
    while True:
        await websocket.send_text(await outbox.get())
```

Notes:

- `WebSocketException` (from `fastapi`) raised in a dependency before `accept()` closes the handshake with that code.
  FastAPI 0.144+ also runs security dependencies (`OAuth2PasswordBearer`, `APIKeyHeader`, ...) on WebSocket routes.
- Browsers cannot set an `Authorization` header on `new WebSocket()`. Options: short-lived token in the query string
  (redact it in access logs), a cookie (then check `Origin` to stop cross-site WebSocket hijacking), or a first
  "auth" message within N seconds.
- Validate every inbound message with Pydantic; cap message size at the proxy and with `websocket.receive_text()`
  limits in your protocol.
- Close codes: `1000` normal, `1001` going away (deploys), `1008` policy violation (auth), `1009` too big,
  `1011` server error, `1012` service restart, `4000-4999` your own (document them).
- FastAPI's native OpenTelemetry records one span per connection (`WS /ws`); 1000/1001 disconnects are not errors.

## Heartbeats and backpressure

- Send an application-level ping or rely on uvicorn's protocol pings (`--ws-ping-interval`, `--ws-ping-timeout` when
  running uvicorn directly); idle proxies close silent sockets.
- One bounded `asyncio.Queue` per connection plus one sender task. When `put_nowait` raises `QueueFull`, close the
  connection with 1013 (try again later) or drop non-critical messages. Never `await websocket.send_*` for each client
  inside the broadcast loop: one slow client stalls everyone.
- Cap connections per worker (e.g. 5,000) and shed with 1013 above it.

## Fan-out across workers and instances

```python
import redis.asyncio as redis


class RedisHub:
    def __init__(self, client: redis.Redis) -> None:
        self.client, self.local = client, {}

    async def publish(self, room: str, user: User, msg: ClientMessage) -> None:
        await self.client.publish(f"room:{room}", msg.model_dump_json())

    async def relay(self) -> None:                # one task per worker, started from a lifespan dependency
        async with self.client.pubsub() as ps:
            await ps.psubscribe("room:*")
            async for item in ps.listen():
                if item["type"] == "pmessage":
                    for queue in self.local.get(item["channel"].decode().removeprefix("room:"), ()):
                        with contextlib.suppress(asyncio.QueueFull):
                            queue.put_nowait(item["data"].decode())
```

- Redis pub/sub is fire-and-forget; use Redis Streams with consumer offsets when clients must catch up after reconnect.
- Managed alternative on Azure: Azure Web PubSub (clients connect to it; your API publishes via REST/SDK), which removes
  sticky-session and connection-count concerns from the API tier.
- Load balancers must support WebSocket upgrade; sticky sessions are only needed if you keep per-connection state
  outside the socket.

## BackgroundTasks vs a queue

```python
from fastapi import BackgroundTasks


@router.post("/orders", status_code=201)
def create_order(body: OrderIn, repo: OrderRepoDep, background_tasks: BackgroundTasks) -> OrderOut:
    order = repo.create(body)
    background_tasks.add_task(send_confirmation_email, order.id)     # pass the ID, not the ORM object
    return order


def send_confirmation_email(order_id: str) -> None:
    with Session(engine) as session:                                  # new session inside the task
        order = session.get(Order, order_id)
        ...
```

| | `BackgroundTasks` | Queue (Celery, ARQ, Dramatiq, Service Bus) |
|-|-------------------|--------------------------------------------|
| Runs | Same process, after the response | Separate workers |
| Survives a crash / deploy | No | Yes (persisted) |
| Retries, scheduling, rate limits | No | Yes |
| Good for | Sub-second side effects you can lose | Emails that must arrive, reports, video, webhooks out |

Tasks run within the request's trace in FastAPI's OpenTelemetry spans but after the response is sent; exceptions in
them are logged, never returned to the client. The request's `yield` dependencies have already cleaned up (default
scope), which is why tasks open their own sessions. Queue design: [background-job-queue-designer](../../../backend-apis/background-job-queue-designer/SKILL.md),
[celery-task-writer](../../../backend-apis/celery-task-writer/SKILL.md).

## Testing WebSockets

```python
def test_chat_requires_token(client):
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws"):
            pass
    assert exc.value.code == 1008


def test_chat_echo(client, token):
    with client.websocket_connect(f"/ws?token={token}") as ws:
        ws.send_text('{"type":"say","room":"r1","text":"hi"}')
        assert ws.receive_json()["text"] == "hi"
```
