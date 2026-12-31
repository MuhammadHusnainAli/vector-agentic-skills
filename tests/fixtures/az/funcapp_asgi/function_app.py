import azure.functions as func
from fastapi import FastAPI

api = FastAPI()


@api.get("/orders/{order_id}")
async def read_order(order_id: str) -> dict[str, str]:
    return {"id": order_id}


app = func.AsgiFunctionApp(app=api, http_auth_level=func.AuthLevel.ANONYMOUS)
