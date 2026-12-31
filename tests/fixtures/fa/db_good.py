from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlmodel import select


async def get_engine() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine("postgresql+asyncpg://app@db/app", pool_size=10, max_overflow=5)
    yield engine
    await engine.dispose()


EngineDep = Annotated[AsyncEngine, Depends(get_engine, scope="lifespan")]


async def get_session(engine: EngineDep) -> AsyncIterator[AsyncSession]:
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session, max_concurrency=15)]
app = FastAPI()


def notify(item_id: int) -> None:
    pass


@app.get("/items")
async def list_items(session: SessionDep) -> list[int]:
    result = await session.execute(select(1))
    return list(result.scalars())


@app.post("/items")
async def create_item(session: SessionDep, tasks: BackgroundTasks) -> dict:
    await session.commit()
    tasks.add_task(notify, 1)
    return {}
