from fastapi import APIRouter

router = APIRouter(tags=["users"])


@router.get("/me")
def me() -> dict:
    return {}


@router.get("/{user_id}/orders")
def user_orders(user_id: int) -> list[dict]:
    return []
