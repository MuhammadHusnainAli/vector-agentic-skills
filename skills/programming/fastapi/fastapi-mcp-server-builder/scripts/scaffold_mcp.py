#!/usr/bin/env python3
"""Scaffold a minimal, runnable FastAPI + MCP server and a pytest file for one integration route.

Modes:
  native         FastAPI app.mcp() (FastAPI 0.169+, fastapi[standard,mcp])
  fastmcp-mount  standalone FastMCP server mounted with http_app() and its lifespan
  sdk-mount      official MCP SDK v2 MCPServer mounted with streamable_http_app() and session_manager.run()

Auth:
  none   no auth (local development only)
  jwt    JWT validation against a JWKS endpoint (FastMCP JWTVerifier; SDK TokenVerifier stub for sdk-mount)
  azure  Microsoft Entra ID via FastMCP AzureProvider (native and fastmcp-mount only)

Writes main.py, test_main.py, pyproject.toml and .env.example into --out. Existing files are never overwritten.

Usage:
    python scaffold_mcp.py --mode native --auth jwt --out ./mcp-demo
    python scaffold_mcp.py --mode sdk-mount --auth none --out ./sdk-demo --name Notes

Exit codes: 0 files written, 2 bad arguments or a target file already exists.
"""

import argparse
import os
import sys

DEPS = {
    "native": ['"fastapi[standard,mcp]>=0.170"'],
    "fastmcp-mount": ['"fastapi[standard]>=0.170"', '"fastmcp>=4.2"'],
    "sdk-mount": ['"fastapi[standard]>=0.170"', '"mcp>=2.4"'],
}

AUTH_FASTMCP = {
    "none": ("", "None"),
    "jwt": (
        "from fastmcp.server.auth.providers.jwt import JWTVerifier\n",
        'JWTVerifier(\n    jwks_uri=os.environ["MCP_JWKS_URI"],\n    issuer=os.environ["MCP_ISSUER"],\n'
        '    audience=os.environ["MCP_AUDIENCE"],\n)',
    ),
    "azure": (
        "from fastmcp.server.auth.providers.azure import AzureProvider\n",
        'AzureProvider(\n    client_id=os.environ["ENTRA_CLIENT_ID"],\n    client_secret=os.environ["ENTRA_CLIENT_SECRET"],\n'
        '    tenant_id=os.environ["ENTRA_TENANT_ID"],\n    base_url=os.environ["PUBLIC_BASE_URL"],\n'
        '    required_scopes=["read"],\n)',
    ),
}

ENV = {
    "none": "",
    "jwt": "MCP_JWKS_URI=https://login.example.com/.well-known/jwks.json\nMCP_ISSUER=https://login.example.com/\nMCP_AUDIENCE=api://{slug}\n",
    "azure": "ENTRA_CLIENT_ID=\nENTRA_CLIENT_SECRET=\nENTRA_TENANT_ID=\nPUBLIC_BASE_URL=http://localhost:8000\n",
}

TOOL_BODY = '''

STOCK = {{"laptop": 5, "mouse": 12}}


class StockLevel(BaseModel):
    item: str
    units: int


@app.get("/items/{{item}}/stock")
def read_stock(item: str) -> StockLevel:
    return StockLevel(item=item, units=STOCK.get(item, 0))


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {{"status": "ok"}}


@mcp.tool{call}
def check_stock(item: str) -> StockLevel:
    """Return how many units of an item (for example 'laptop') are in stock."""
    return StockLevel(item=item, units=STOCK.get(item, 0))
'''


def main_native(name, auth):
    imp, expr = AUTH_FASTMCP[auth]
    auth_arg = "" if auth == "none" else f"auth={expr}"
    return (f'"""{name}: FastAPI app with a native MCP server at /mcp (app.mcp())."""\n\nimport os  # noqa: F401\n\n'
            f"from fastapi import FastAPI\n{imp}from pydantic import BaseModel\n\n"
            f'app = FastAPI(title="{name}", version="0.1.0")\n'
            f"# FastAPI dependencies do not protect MCP tools: pass auth here. Set FASTAPI_PUBLIC_URL in production.\n"
            f"mcp = app.mcp({auth_arg})\n" + TOOL_BODY.format(call=""))


def main_fastmcp(name, auth):
    imp, expr = AUTH_FASTMCP[auth]
    auth_arg = "" if auth == "none" else f", auth={expr}"
    return (f'"""{name}: FastAPI app with a standalone FastMCP server mounted at /mcp."""\n\nimport os  # noqa: F401\n\n'
            f"from fastapi import FastAPI\nfrom fastmcp import FastMCP\n{imp}from pydantic import BaseModel\n\n"
            f'mcp = FastMCP("{name}", mask_error_details=True{auth_arg})\n'
            f'mcp_app = mcp.http_app(path="/mcp")\n'
            f"app = FastAPI(title=\"{name}\", lifespan=mcp_app.lifespan)  # combine_lifespans() if the app has its own\n"
            + TOOL_BODY.format(call="")
            + '\n\napp.mount("/", mcp_app)  # last: a mount at / matches every path\n')


def main_sdk(name, auth):
    verifier = ""
    ctor = f'MCPServer("{name}")'
    if auth == "jwt":
        verifier = '''

class JwksTokenVerifier(TokenVerifier):
    """Replace verify() with PyJWT + PyJWKClient validation (issuer, audience, expiry, algorithms)."""

    async def verify_token(self, token: str) -> AccessToken | None:
        claims = await verify_jwt(token)
        if claims is None:
            return None
        return AccessToken(token=token, client_id=claims.get("azp", "unknown"), scopes=claims.get("scp", "").split(),
                           expires_at=claims.get("exp"), resource=RESOURCE)


async def verify_jwt(token: str) -> dict | None:
    raise NotImplementedError("validate the JWT here")

'''
        ctor = (f'MCPServer(\n    "{name}",\n    token_verifier=JwksTokenVerifier(),\n    auth=AuthSettings(\n'
                f'        issuer_url=AnyHttpUrl(os.environ["MCP_ISSUER"]),\n        resource_server_url=AnyHttpUrl(RESOURCE),\n'
                f'        required_scopes=["mcp.read"],\n    ),\n)')
    auth_imports = ("from mcp.server.auth.provider import AccessToken, TokenVerifier\nfrom mcp.server.auth.settings import AuthSettings\n"
                    "from pydantic import AnyHttpUrl\n") if auth == "jwt" else ""
    return (f'"""{name}: FastAPI app with an official MCP SDK v2 server mounted at /mcp."""\n\nimport os\n'
            "from collections.abc import AsyncIterator\nfrom contextlib import asynccontextmanager\n\n"
            "from fastapi import FastAPI\nfrom mcp.server import MCPServer\n"
            f"{auth_imports}from mcp.server.transport_security import TransportSecuritySettings\nfrom pydantic import BaseModel\n\n"
            'RESOURCE = os.environ.get("MCP_RESOURCE_URL", "http://127.0.0.1:8000/mcp")\n'
            'PUBLIC_HOSTS = [h for h in os.environ.get("MCP_ALLOWED_HOSTS", "").split(",") if h]\n'
            f"{verifier}\nmcp = {ctor}\n\n"
            "security = TransportSecuritySettings(allowed_hosts=[\"127.0.0.1:*\", \"localhost:*\", \"testserver\", *PUBLIC_HOSTS])\n"
            "mcp_app = mcp.streamable_http_app(transport_security=security)  # creates mcp.session_manager\n\n\n"
            "@asynccontextmanager\nasync def lifespan(app: FastAPI) -> AsyncIterator[None]:\n"
            "    async with mcp.session_manager.run():  # a mounted app's own lifespan never runs\n        yield\n\n\n"
            f'app = FastAPI(title="{name}", lifespan=lifespan)\n'
            + TOOL_BODY.format(call="()")
            + '\n\napp.mount("/", mcp_app)  # last: a mount at / matches every path\n')


TEST_FASTMCP = '''"""Tests: REST endpoint with TestClient, MCP tool in memory with the FastMCP Client."""

import pytest
from fastapi.testclient import TestClient
from fastmcp import Client

from main import app, mcp

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_rest_endpoint():
    with TestClient(app) as client:
        response = client.get("/items/laptop/stock")
    assert response.status_code == 200
    assert response.json() == {"item": "laptop", "units": 5}


async def test_check_stock_tool():
    async with Client(mcp) as client:  # in memory: no HTTP, no auth
        tools = {tool.name for tool in await client.list_tools()}
        assert "check_stock" in tools
        result = await client.call_tool("check_stock", {"item": "mouse"})
    assert not result.is_error
    assert result.structured_content == {"item": "mouse", "units": 12}
'''

TEST_SDK = '''"""Tests: REST endpoint with TestClient, MCP tool in memory with the MCP SDK Client."""

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from main import app, mcp

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_rest_endpoint():
    with TestClient(app) as client:
        response = client.get("/items/laptop/stock")
    assert response.json() == {"item": "laptop", "units": 5}


async def test_check_stock_tool():
    async with Client(mcp, raise_exceptions=True) as client:  # in memory: auth is not applied
        result = await client.call_tool("check_stock", {"item": "mouse"})
    assert not result.is_error
    assert result.structured_content == {"item": "mouse", "units": 12}
'''


def pyproject(slug, mode):
    deps = ",\n    ".join(DEPS[mode])
    return (f'[project]\nname = "{slug}"\nversion = "0.1.0"\nrequires-python = ">=3.11"\ndependencies = [\n    {deps},\n]\n\n'
            '[dependency-groups]\ndev = ["pytest>=8", "anyio>=4"]\n\n[tool.fastapi]\nentrypoint = "main:app"\n')


def main():
    ap = argparse.ArgumentParser(description="Scaffold a FastAPI + MCP server.")
    ap.add_argument("--mode", required=True, choices=["native", "fastmcp-mount", "sdk-mount"])
    ap.add_argument("--auth", default="none", choices=["none", "jwt", "azure"])
    ap.add_argument("--out", required=True, help="output directory (created if missing)")
    ap.add_argument("--name", default="Store", help="server and app title (default: Store)")
    args = ap.parse_args()

    if args.mode == "sdk-mount" and args.auth == "azure":
        print("error: --auth azure needs FastMCP's AzureProvider; use --mode native or fastmcp-mount, "
              "or --auth jwt with an Entra JWKS for sdk-mount", file=sys.stderr)
        sys.exit(2)
    slug = "".join(c if c.isalnum() else "-" for c in args.name.lower()).strip("-") or "mcp-app"
    builder = {"native": main_native, "fastmcp-mount": main_fastmcp, "sdk-mount": main_sdk}[args.mode]
    files = {
        "main.py": builder(args.name, args.auth),
        "test_main.py": TEST_SDK if args.mode == "sdk-mount" else TEST_FASTMCP,
        "pyproject.toml": pyproject(slug, args.mode),
        ".env.example": ENV[args.auth].format(slug=slug) + ("FASTAPI_PUBLIC_URL=https://api.example.com\n" if args.mode == "native"
                                                          else "MCP_ALLOWED_HOSTS=api.example.com,api.example.com:*\n"),
    }
    existing = [f for f in files if os.path.exists(os.path.join(args.out, f))]
    if existing:
        print(f"error: refusing to overwrite existing file(s) in {args.out}: {', '.join(existing)}", file=sys.stderr)
        sys.exit(2)
    os.makedirs(args.out, exist_ok=True)
    for fname, content in files.items():
        with open(os.path.join(args.out, fname), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
        print(f"wrote {os.path.join(args.out, fname)}")
    print(f"mode={args.mode} auth={args.auth}. Next: cd {args.out} && uv sync && uv run pytest && uv run fastapi dev")


if __name__ == "__main__":
    main()
