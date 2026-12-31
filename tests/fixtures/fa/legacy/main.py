import time

import requests
from fastapi import Depends, FastAPI, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, ORJSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, BaseSettings, validator

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class Settings(BaseSettings):
    db_url: str = "sqlite://"

    class Config:
        env_file = ".env"


class Item(BaseModel):
    name: str

    class Config:
        orm_mode = True

    @validator("name")
    def strip(cls, v):
        return v.strip()


app = FastAPI(root_path="/api", default_response_class=ORJSONResponse)


@app.on_event("startup")
def startup():
    app.state.client = requests.Session()


def get_db():
    yield None


@app.get("/items")
def list_items(q: str = Query(None, min_length=2, regex="^[a-z]+$"), limit: int = Query(20, ge=1, custom="x"), db=Depends(get_db)):
    item = Item.parse_obj({"name": "a"})
    return JSONResponse(content=jsonable_encoder([item.dict(exclude_unset=True)]))


@app.get("/slow")
async def slow():
    time.sleep(1)
    return requests.get("https://example.com").json()


@app.get("/events")
async def events():
    def gen():
        yield "data: hello\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


for route in app.routes:
    print(route.path)

app.mount("/", StaticFiles(directory="dist", html=True), name="spa")
