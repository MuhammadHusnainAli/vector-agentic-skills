import anyio
from asyncer import asyncify
from fastapi import APIRouter

router = APIRouter()


def build_pdf(order_id: int) -> bytes:
    import time
    time.sleep(0.1)  # sync helper, called through asyncify
    return b"%PDF"


@router.get("/orders/{order_id}/pdf")
async def order_pdf(order_id: int, client: "ClientDep", session: "AsyncSessionDep") -> bytes:
    await anyio.sleep(0)
    await session.execute("SELECT 1")
    await client.get("/rates")
    return await asyncify(build_pdf)(order_id)


@router.get("/sync-is-fine")
def sync_handler():
    import time
    time.sleep(0.01)
    return {"ok": True}
