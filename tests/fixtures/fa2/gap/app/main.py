from fastapi import APIRouter, FastAPI

from app.routers import items
from app.routers.users import router as users_router

app = FastAPI()
api = APIRouter(prefix="/api/v1")
api.include_router(items.router)
api.include_router(users_router, prefix="/users")
app.include_router(api)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
