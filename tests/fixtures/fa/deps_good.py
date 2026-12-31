from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI


def get_settings() -> dict:
    return {"url": "sqlite://"}


LifespanSettings = Annotated[dict, Depends(get_settings, scope="lifespan")]


def get_engine(settings: LifespanSettings) -> Iterator[object]:
    engine = object()
    yield engine


EngineDep = Annotated[object, Depends(get_engine, scope="lifespan")]


@contextmanager
def get_session(engine: EngineDep) -> Iterator[object]:
    session = object()
    try:
        yield session
    except Exception:
        print("rollback")
        raise


SessionDep = Annotated[object, Depends(get_session, max_concurrency=5)]


class Repo:
    def __init__(self, session: object) -> None:
        self.session = session


def get_repo(session: SessionDep) -> Repo:
    return Repo(session)


RepoDep = Annotated[Repo, Depends(get_repo)]
app = FastAPI()


def audit(order_id: int) -> None:
    pass


@app.get("/orders")
def list_orders(repo: RepoDep) -> list[str]:
    return []


@app.post("/orders")
def create_order(tasks: BackgroundTasks, session: SessionDep) -> dict:
    tasks.add_task(audit, 1)
    return {}
