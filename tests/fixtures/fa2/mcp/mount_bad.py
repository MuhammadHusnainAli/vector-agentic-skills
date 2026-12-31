from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import JWTVerifier
from mcp.server import MCPServer

tools = FastMCP("Tools", auth=JWTVerifier(jwks_uri="https://x/jwks", issuer="https://x/", audience="tools"))
notes = MCPServer("Notes")

mcp_app = tools.http_app(path="/mcp")
app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"])

app.mount("/", mcp_app)
app.mount("/notes", notes.streamable_http_app())


@app.get("/status")
def status() -> dict[str, str]:
    return {"status": "ok"}
