import time
from typing import Annotated

import requests
from fastapi import BackgroundTasks, Depends, FastAPI, Request

app = FastAPI()


def get_settings() -> dict:
    return {"url": "sqlite://"}


def get_engine(settings: Annotated[dict, Depends(get_settings)]):
    yield object()


EngineDep = Annotated[object, Depends(get_engine, scope="lifespan")]


def get_session(engine: EngineDep):
    session = object()
    try:
        yield session
    except Exception:
        print("rollback")


class Repo:
    def __init__(self, session: object) -> None:
        self.session = session


@app.on_event("startup")
def startup() -> None:
    app.state.client = object()


def audit(session: object) -> None:
    pass


@app.get("/orders")
async def list_orders(
    request: Request,
    session: Annotated[object, Depends(get_session, max_concurrency=5)],
    repo: Repo = Depends(Repo),
) -> list[str]:
    time.sleep(0.1)
    client = request.app.state.client
    return []


@app.post("/orders")
def create_order(tasks: BackgroundTasks, session: Annotated[object, Depends(get_session, max_concurrency=5)]) -> dict:
    tasks.add_task(audit, session)
    return {}


@app.get("/rates")
async def rates() -> dict:
    return requests.get("https://example.com").json()
