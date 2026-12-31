from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, WebSocket, WebSocketDisconnect
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel

router = APIRouter()


class Token(BaseModel):
    text: str


def get_session():
    yield object()


SessionDep = Annotated[object, Depends(get_session)]


@router.post("/chat", response_class=EventSourceResponse)
async def chat(request: Request, session: SessionDep) -> AsyncIterable[ServerSentEvent]:
    while True:
        if await request.is_disconnected():
            break
        yield ServerSentEvent(data=Token(text="hi"), event="token")
    yield ServerSentEvent(raw_data="[DONE]", event="done")


@router.get("/export")
async def export() -> AsyncIterable[Token]:
    yield Token(text="a")


@router.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            await websocket.send_text(await websocket.receive_text())
    except WebSocketDisconnect:
        pass


def send_email(order_id: str) -> None:
    pass


@router.post("/orders")
def create(session: SessionDep, background_tasks: BackgroundTasks) -> dict:
    background_tasks.add_task(send_email, "ord_1")
    return {}
