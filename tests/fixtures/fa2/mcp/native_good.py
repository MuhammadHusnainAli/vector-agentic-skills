from typing import Annotated

from fastapi import Depends, FastAPI
from fastmcp.dependencies import Depends as MCPDepends
from fastmcp.server.auth.providers.jwt import JWTVerifier

app = FastAPI(title="Store")
mcp = app.mcp(auth=JWTVerifier(jwks_uri="https://login.example.com/jwks", issuer="https://login.example.com/", audience="store"))


def get_stock() -> dict[str, int]:
    return {"laptop": 5}


Stock = Annotated[dict[str, int], Depends(get_stock), MCPDepends(get_stock)]


@app.get("/items/{item}")
def read_item(item: str, stock: Stock) -> int:
    return stock.get(item, 0)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@mcp.tool
def check_stock(item: str, stock: Stock) -> int:
    """Get the number of units of an item in stock."""
    return stock.get(item, 0)
