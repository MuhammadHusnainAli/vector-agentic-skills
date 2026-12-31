import json
import time
from typing import Annotated

import requests
from fastapi import APIRouter, BackgroundTasks, Depends, WebSocket
from fastapi.responses import StreamingResponse
from sqlmodel import Session

router = APIRouter()


def get_session():
    yield object()


ShortSession = Annotated[Session, Depends(get_session, scope="function")]


@router.get("/events")
async def events():
    async def gen():
        while True:
            time.sleep(1)
            yield f"data: {json.dumps({'tick': 1})}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


@router.get("/rows", response_class=StreamingResponse)
async def rows(session: ShortSession):
    data = requests.get("https://example.com/rows").json()
    for row in data:
        yield json.dumps(row).encode() + b"\n"


@router.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    while True:
        msg = await websocket.receive_text()
        await websocket.send_text(msg)


def audit(session: Session) -> None:
    pass


@router.post("/orders")
def create(session: ShortSession, background_tasks: BackgroundTasks) -> dict:
    background_tasks.add_task(audit, session)
    return {}
