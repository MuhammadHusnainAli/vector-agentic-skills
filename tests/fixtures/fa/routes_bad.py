from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Query
from pydantic import BaseModel

app = FastAPI()
router = APIRouter(prefix="/v1")


class Filters(BaseModel):
    status: str | None = None


class User(BaseModel):
    id: int
    name: str


def get_db():
    yield None


@router.post("/createUser")
def create_user(payload: dict) -> User:
    return User(id=1, name=payload["name"])


@router.api_route("/users/{userId}", methods=["GET", "PUT"])
def user_endpoint(userId: int):
    return {"id": userId}


@router.get("/users")
def list_users(filters: Filters, db=Depends(get_db)) -> list[User]:
    return []


@router.get("/search")
def search(q: str = Query(None, regex="^[a-z]+$")) -> dict[str, Any]:
    return {}


app.include_router(router)
