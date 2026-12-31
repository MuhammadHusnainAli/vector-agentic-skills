from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel import Session, SQLModel, create_engine, select

engine = create_engine("postgresql+asyncpg://app@db/app")
async_engine = create_async_engine("postgresql://app@db/app")
SessionLocal = async_sessionmaker(async_engine)
global_session = Session(engine)
SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
app = FastAPI()


def notify(session: Session) -> None:
    pass


@app.get("/items")
async def list_items(session: SessionDep) -> list[dict]:
    return list(session.exec(select(SQLModel)).all())


@app.post("/items")
def create_item(session: SessionDep, tasks: BackgroundTasks) -> dict:
    rows = session.query(SQLModel).all()
    tasks.add_task(notify, session)
    return {}
