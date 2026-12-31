from typing import Annotated

from fastapi import Depends, FastAPI
from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import StaticTokenVerifier

app = FastAPI(title="Store")
mcp = app.mcp()


def current_user() -> str:
    return "alice"


UserDep = Annotated[str, Depends(current_user)]


@mcp.tool
def delete_order(order_id: str, user: UserDep) -> None:
    """Delete an order."""


@mcp.tool
def list_orders(customer, limit: int = 10):
    return []


@mcp.custom_route("/health", methods=["GET"])
async def health(request):
    return None


generated = FastMCP.from_fastapi(app)
dev_auth = StaticTokenVerifier(tokens={"dev": {"client_id": "dev", "scopes": []}})
