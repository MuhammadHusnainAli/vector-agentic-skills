from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Path, Query, status
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field


def unique_id(route: APIRoute) -> str:
    return f"{route.tags[0]}-{route.name}" if route.tags else route.name


app = FastAPI(generate_unique_id_function=unique_id)
router = APIRouter(prefix="/users", tags=["users"])


class Pagination(BaseModel):
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)


class UserCreate(BaseModel):
    name: str


class User(BaseModel):
    id: int
    name: str


def get_db():
    yield None


DbDep = Annotated[None, Depends(get_db)]
PageDep = Annotated[Pagination, Query()]


@router.get("")
def list_users(page: PageDep, db: DbDep) -> list[User]:
    return []


@router.get("/{user_id}")
def get_user(user_id: Annotated[int, Path(ge=1)], db: DbDep) -> User:
    return User(id=user_id, name="x")


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: DbDep) -> User:
    return User(id=1, name=payload.name)


@router.get("/search/by-name")
def search_users(q: Annotated[str, Query(min_length=1, pattern="^[a-z]+$")], page: PageDep) -> list[User]:
    return []


app.include_router(router)
