from fastapi import APIRouter, WebSocket

router = APIRouter(prefix="/items", tags=["items"])


@router.get("/")
def list_items() -> list[dict]:
    return []


@router.post("/", status_code=201)
def create_item(item: dict) -> dict:
    return item


@router.get("/{item_id}")
def read_item(item_id: int) -> dict:
    return {}


@router.api_route("/{item_id}", methods=["PUT", "PATCH"])
def update_item(item_id: int, item: dict) -> dict:
    return item


@router.delete("/{item_id}", status_code=204)
def delete_item(item_id: int) -> None:
    return None


@router.websocket("/live")
async def live(websocket: WebSocket):
    await websocket.accept()
