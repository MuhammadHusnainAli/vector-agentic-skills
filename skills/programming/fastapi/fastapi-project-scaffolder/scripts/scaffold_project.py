#!/usr/bin/env python3
"""Generate a production-ready FastAPI project (FastAPI 0.170+, Pydantic 2, uv, Ruff, ty).

Layout (package name defaults to "app"):

    pyproject.toml            [tool.fastapi] entrypoint, uv dependency groups, Ruff (incl. FAST rules), pytest
    Dockerfile .dockerignore  uv-based image that runs `fastapi run`
    .env.example .gitignore README.md
    src/app/main.py           module-level `app = FastAPI(...)`, routers, body limit (and `app.mcp()` with --mcp)
    src/app/core/config.py    pydantic-settings Settings + SettingsDep
    src/app/api/deps.py       shared Annotated dependency aliases
    src/app/api/routers/      health.py, items.py (one operation per function, typed responses)
    src/app/schemas/          request/response models and parameter models
    src/app/services/         business logic, no FastAPI imports
    src/app/repositories/     data access (SQLModel or in-memory)
    src/app/db.py models.py   engine as a lifespan dependency, session per request (--db sqlmodel)
    src/app/mcp_server.py     MCP tools registered on app.mcp() (--mcp)
    tests/                    TestClient tests with dependency overrides

Usage:
    python scaffold_project.py my-service                    # writes ./my-service
    python scaffold_project.py my-service --db none --mcp
    python scaffold_project.py out --name billing-api --package billing --dry-run
    python scaffold_project.py out --dry-run --json

Exit codes: 0 project written (or listed with --dry-run), 2 bad arguments or the output
directory exists and is not empty (nothing is ever overwritten).
"""

import argparse
import json
import keyword
import re
import sys
from pathlib import Path

FASTAPI_PIN = "0.170.8"

PYPROJECT = '''[project]
name = "__NAME__"
version = "0.1.0"
description = "__NAME__ API"
readme = "README.md"
requires-python = ">=3.11"
dependencies = [
    "fastapi[__EXTRAS__]>=__FASTAPI__",
    "pydantic-settings>=2.16",
__EXTRA_DEPS__]

[dependency-groups]
dev = [
    "pytest>=8.4",
    "ruff>=0.14",
    "ty>=0.0.1",
]

[build-system]
requires = ["hatchling>=1.27"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/__PKG__"]

[tool.fastapi]
entrypoint = "__PKG__.main:app"

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
# FAST = Ruff's FastAPI rules (Annotated dependencies, redundant response_model, unused path params)
select = ["E", "F", "I", "UP", "B", "ASYNC", "S", "FAST"]
ignore = ["S101"]

[tool.pytest.ini_options]
testpaths = ["tests"]
'''

CONFIG = '''from functools import lru_cache
from typing import Annotated, Literal

from fastapi import Depends
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration from environment variables (prefix APP_) and an optional .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="APP_", extra="ignore")

    environment: Literal["local", "test", "staging", "production"] = "local"
    max_body_size: int = 1024 * 1024
__SETTINGS_FIELDS__

@lru_cache
def get_settings() -> Settings:
    return Settings()


SettingsDep = Annotated[Settings, Depends(get_settings)]
'''

SETTINGS_DB = '''    database_url: str = "sqlite:///./app.db"
    db_pool_size: int = 5
'''

SETTINGS_MCP = '''    # Production MCP auth: tokens from your identity provider, verified with its JWKS.
    mcp_jwks_uri: str | None = None
    mcp_issuer: str | None = None
    mcp_audience: str | None = None
'''

MAIN = '''from fastapi import FastAPI

from __PKG__.api.routers import health, items
from __PKG__.core.config import get_settings
__MCP_IMPORT__
settings = get_settings()

app = FastAPI(
    title="__NAME__",
    version="0.1.0",
    max_body_size=settings.max_body_size,
    # Hide the interactive docs in production; keep the schema for SDK generation in CI.
    docs_url=None if settings.environment == "production" else "/docs",
    redoc_url=None,
)

app.include_router(health.router)
app.include_router(items.router, prefix="/v1")
__MCP_MOUNT__'''

MCP_IMPORT = "from __PKG__.mcp_server import build_auth, register_tools\n"
MCP_MOUNT = '''
# MCP server at /mcp (stateless Streamable HTTP). FastAPI dependencies do NOT protect it:
# authentication comes only from auth=. Set FASTAPI_PUBLIC_URL when deployed.
mcp = app.mcp(auth=build_auth(settings))
register_tools(mcp)
'''

MCP_SERVER = '''from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import JWTVerifier

from __PKG__.core.config import Settings


def build_auth(settings: Settings) -> JWTVerifier | None:
    """JWT verification for the MCP endpoint. Returns None (open server) only outside production."""
    if settings.mcp_jwks_uri:
        return JWTVerifier(
            jwks_uri=settings.mcp_jwks_uri,
            issuer=settings.mcp_issuer,
            audience=settings.mcp_audience,
        )
    if settings.environment == "production":
        raise RuntimeError("Set APP_MCP_JWKS_URI: the MCP server must not run unauthenticated in production")
    return None


def register_tools(mcp: FastMCP) -> None:
    @mcp.tool
    def service_info() -> dict[str, str]:
        """Return the service name and version."""
        return {"name": mcp.name, "version": str(mcp.version)}
'''

DEPS = '''"""Shared dependency aliases. Import these in routers instead of repeating Depends(...)."""
from typing import Annotated

from fastapi import Depends

from __PKG__.repositories.items import ItemRepository, get_item_repository
from __PKG__.services.items import ItemService


def get_item_service(repository: Annotated[ItemRepository, Depends(get_item_repository)]) -> ItemService:
    return ItemService(repository)


ItemServiceDep = Annotated[ItemService, Depends(get_item_service)]
'''

HEALTH = '''from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/healthz", operation_id="health_check")
def health_check() -> dict[str, str]:
    """Liveness probe: the process is up. Keep it free of dependencies."""
    return {"status": "ok"}
'''

ITEMS_ROUTER = '''from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status

from __PKG__.api.deps import ItemServiceDep
from __PKG__.schemas.items import ItemCreate, ItemPage, ItemPublic, Pagination

router = APIRouter(prefix="/items", tags=["items"])

ItemId = Annotated[int, Path(ge=1)]


@router.get("", operation_id="list_items")
def list_items(service: ItemServiceDep, page: Annotated[Pagination, Query()]) -> ItemPage:
    return service.list(page)


@router.get("/{item_id}", operation_id="get_item")
def get_item(item_id: ItemId, service: ItemServiceDep) -> ItemPublic:
    item = service.get(item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return item


@router.post("", status_code=status.HTTP_201_CREATED, operation_id="create_item")
def create_item(payload: ItemCreate, service: ItemServiceDep) -> ItemPublic:
    return service.create(payload)
'''

SCHEMAS = '''from pydantic import BaseModel, ConfigDict, Field


class ItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    price: float = Field(gt=0)


class ItemPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    price: float


class Pagination(BaseModel):
    """Query parameter model: clients send ?limit=20&offset=0."""

    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)


class ItemPage(BaseModel):
    items: list[ItemPublic]
    limit: int
    offset: int
'''

SERVICE = '''from __PKG__.repositories.items import ItemRepository
from __PKG__.schemas.items import ItemCreate, ItemPage, ItemPublic, Pagination


class ItemService:
    """Business rules. No FastAPI imports here, so it is reusable from jobs, CLIs and MCP tools."""

    def __init__(self, repository: ItemRepository) -> None:
        self.repository = repository

    def list(self, page: Pagination) -> ItemPage:
        rows = self.repository.list(limit=page.limit, offset=page.offset)
        return ItemPage(items=[ItemPublic.model_validate(r) for r in rows], limit=page.limit, offset=page.offset)

    def get(self, item_id: int) -> ItemPublic | None:
        row = self.repository.get(item_id)
        return ItemPublic.model_validate(row) if row is not None else None

    def create(self, payload: ItemCreate) -> ItemPublic:
        return ItemPublic.model_validate(self.repository.create(payload))
'''

REPO_MEMORY = '''from itertools import count
from typing import Any

from __PKG__.schemas.items import ItemCreate


class ItemRepository:
    """In-memory store. Replace with a database repository (see fastapi-database-integrator)."""

    def __init__(self) -> None:
        self._rows: dict[int, dict[str, Any]] = {}
        self._ids = count(1)

    def list(self, limit: int, offset: int) -> list[dict[str, Any]]:
        return list(self._rows.values())[offset : offset + limit]

    def get(self, item_id: int) -> dict[str, Any] | None:
        return self._rows.get(item_id)

    def create(self, payload: ItemCreate) -> dict[str, Any]:
        row = {"id": next(self._ids), **payload.model_dump()}
        self._rows[row["id"]] = row
        return row


_store = ItemRepository()


def get_item_repository() -> ItemRepository:
    return _store
'''

REPO_DB = '''from collections.abc import Sequence

from sqlmodel import Session, select

from __PKG__.db import SessionDep
from __PKG__.models import Item
from __PKG__.schemas.items import ItemCreate


class ItemRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list(self, limit: int, offset: int) -> Sequence[Item]:
        return self.session.exec(select(Item).order_by(Item.id).offset(offset).limit(limit)).all()

    def get(self, item_id: int) -> Item | None:
        return self.session.get(Item, item_id)

    def create(self, payload: ItemCreate) -> Item:
        item = Item.model_validate(payload)
        self.session.add(item)
        self.session.commit()
        self.session.refresh(item)
        return item


def get_item_repository(session: SessionDep) -> ItemRepository:
    return ItemRepository(session)
'''

DB = '''from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, create_engine

from __PKG__.core.config import Settings, get_settings

LifespanSettings = Annotated[Settings, Depends(get_settings, scope="lifespan")]


def get_engine(settings: LifespanSettings) -> Iterator[Engine]:
    """One engine (connection pool) per worker process, created at startup and disposed at shutdown."""
    connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
    engine = create_engine(
        settings.database_url,
        pool_size=settings.db_pool_size,
        pool_pre_ping=True,
        connect_args=connect_args,
    )
    if settings.environment == "local":
        SQLModel.metadata.create_all(engine)  # use Alembic migrations everywhere else
    yield engine
    engine.dispose()


EngineDep = Annotated[Engine, Depends(get_engine, scope="lifespan")]


def get_session(engine: EngineDep) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
'''

MODELS = '''from sqlmodel import Field, SQLModel


class Item(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(min_length=1, max_length=200, index=True)
    price: float = Field(gt=0)
'''

CONFTEST_MEMORY = '''from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from __PKG__.main import app
from __PKG__.repositories.items import ItemRepository, get_item_repository


@pytest.fixture
def client() -> Iterator[TestClient]:
    repository = ItemRepository()
    app.dependency_overrides[get_item_repository] = lambda: repository
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
'''

CONFTEST_DB = '''from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, create_engine

from __PKG__.db import get_engine
from __PKG__.main import app


def get_test_engine() -> Iterator[Engine]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def client() -> Iterator[TestClient]:
    # Override the lifespan dependency BEFORE entering TestClient so startup uses it.
    app.dependency_overrides[get_engine] = get_test_engine
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
'''

TEST_ITEMS = '''from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}


def test_create_then_get_item(client: TestClient) -> None:
    created = client.post("/v1/items", json={"name": "Plumbus", "price": 9.5})
    assert created.status_code == 201
    item_id = created.json()["id"]
    assert client.get(f"/v1/items/{item_id}").json()["name"] == "Plumbus"


def test_missing_item_is_404(client: TestClient) -> None:
    assert client.get("/v1/items/999").status_code == 404


def test_rejects_unknown_fields_and_bad_price(client: TestClient) -> None:
    assert client.post("/v1/items", json={"name": "x", "price": 0}).status_code == 422
    assert client.post("/v1/items", json={"name": "x", "price": 1, "admin": True}).status_code == 422


def test_pagination_bounds(client: TestClient) -> None:
    assert client.get("/v1/items", params={"limit": 101}).status_code == 422
    assert client.get("/v1/items", params={"limit": 5}).json()["limit"] == 5
'''

DOCKERFILE = '''# syntax=docker/dockerfile:1
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
WORKDIR /app

# Dependencies first so code changes don't invalidate this layer. Run `uv lock` before building.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project

COPY README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev

RUN useradd --uid 10001 --no-create-home appuser
USER appuser
ENV PATH="/app/.venv/bin:$PATH" APP_ENVIRONMENT=production
EXPOSE 8000

# One process per container; scale with replicas. Add --proxy-headers behind a TLS-terminating proxy.
CMD ["fastapi", "run", "--port", "8000"]
'''

DOCKERIGNORE = ".venv\n.git\n.env\n__pycache__\n*.pyc\n.pytest_cache\n.ruff_cache\ntests\n"
GITIGNORE = ".venv/\n__pycache__/\n*.pyc\n.env\n*.db\n.pytest_cache/\n.ruff_cache/\ndist/\n"

README = '''# __NAME__

FastAPI __FASTAPI__+ service scaffolded with `scaffold_project.py`.

```bash
uv sync                      # create .venv with runtime + dev dependencies
cp .env.example .env
uv run fastapi dev           # http://127.0.0.1:8000/docs (entrypoint from [tool.fastapi])
uv run pytest
uv run ruff check . && uv run ruff format --check . && uv run ty check
uv lock && docker build -t __NAME__ .
```

Layout: routers in `src/__PKG__/api/routers`, schemas in `src/__PKG__/schemas`, business logic in
`src/__PKG__/services`, data access in `src/__PKG__/repositories`, settings in `src/__PKG__/core/config.py`.
'''


def env_example(db, mcp):
    lines = ["APP_ENVIRONMENT=local", "APP_MAX_BODY_SIZE=1048576"]
    if db:
        lines += ["APP_DATABASE_URL=sqlite:///./app.db", "APP_DB_POOL_SIZE=5"]
    if mcp:
        lines += ["# APP_MCP_JWKS_URI=https://login.example.com/.well-known/jwks.json",
                  "# APP_MCP_ISSUER=https://login.example.com/", "# APP_MCP_AUDIENCE=api://my-api",
                  "# FASTAPI_PUBLIC_URL=https://api.example.com"]
    return "\n".join(lines) + "\n"


def build(name, pkg, db, mcp):
    extras = "standard,mcp" if mcp else "standard"
    extra_deps = '    "sqlmodel>=0.0.67",\n' if db else ""
    fields = (SETTINGS_DB if db else "") + (SETTINGS_MCP if mcp else "")
    files = {
        "pyproject.toml": PYPROJECT.replace("__EXTRAS__", extras).replace("__EXTRA_DEPS__", extra_deps),
        "README.md": README,
        ".env.example": env_example(db, mcp),
        ".gitignore": GITIGNORE,
        ".dockerignore": DOCKERIGNORE,
        "Dockerfile": DOCKERFILE,
        f"src/{pkg}/__init__.py": "",
        f"src/{pkg}/main.py": MAIN.replace("__MCP_IMPORT__", MCP_IMPORT if mcp else "")
                                  .replace("__MCP_MOUNT__", MCP_MOUNT if mcp else ""),
        f"src/{pkg}/core/__init__.py": "",
        f"src/{pkg}/core/config.py": CONFIG.replace("__SETTINGS_FIELDS__", fields),
        f"src/{pkg}/api/__init__.py": "",
        f"src/{pkg}/api/deps.py": DEPS,
        f"src/{pkg}/api/routers/__init__.py": "",
        f"src/{pkg}/api/routers/health.py": HEALTH,
        f"src/{pkg}/api/routers/items.py": ITEMS_ROUTER,
        f"src/{pkg}/schemas/__init__.py": "",
        f"src/{pkg}/schemas/items.py": SCHEMAS,
        f"src/{pkg}/services/__init__.py": "",
        f"src/{pkg}/services/items.py": SERVICE,
        f"src/{pkg}/repositories/__init__.py": "",
        f"src/{pkg}/repositories/items.py": REPO_DB if db else REPO_MEMORY,
        "tests/__init__.py": "",
        "tests/conftest.py": CONFTEST_DB if db else CONFTEST_MEMORY,
        "tests/test_items.py": TEST_ITEMS,
    }
    if db:
        files[f"src/{pkg}/db.py"] = DB
        files[f"src/{pkg}/models.py"] = MODELS
    if mcp:
        files[f"src/{pkg}/mcp_server.py"] = MCP_SERVER
    out = {}
    for path, text in sorted(files.items()):
        out[path] = (text.replace("__PKG__", pkg).replace("__NAME__", name)
                     .replace("__FASTAPI__", FASTAPI_PIN))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("output", help="directory to create (must not exist or be empty)")
    ap.add_argument("--name", help="project/distribution name (default: output folder name)")
    ap.add_argument("--package", default="app", help="import package under src/ (default: app)")
    ap.add_argument("--db", choices=["sqlmodel", "none"], default="sqlmodel", help="data layer (default: sqlmodel)")
    ap.add_argument("--mcp", action="store_true", help="add an MCP server with app.mcp() (fastapi[mcp])")
    ap.add_argument("--dry-run", action="store_true", help="list the files without writing")
    ap.add_argument("--json", action="store_true", help="print the file list as JSON")
    args = ap.parse_args()

    out = Path(args.output)
    name = args.name or out.resolve().name
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        print(f"error: invalid project name {name!r}", file=sys.stderr)
        return 2
    if not args.package.isidentifier() or keyword.iskeyword(args.package):
        print(f"error: --package {args.package!r} is not a valid Python identifier", file=sys.stderr)
        return 2
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        print(f"error: {args.output} exists and is not an empty directory; refusing to overwrite", file=sys.stderr)
        return 2

    files = build(name, args.package, args.db == "sqlmodel", args.mcp)
    if args.json:
        print(json.dumps({"output": str(out), "name": name, "package": args.package, "db": args.db,
                          "mcp": args.mcp, "dry_run": args.dry_run, "files": list(files)}, indent=2))
    else:
        verb = "Would write" if args.dry_run else "Writing"
        print(f"{verb} {len(files)} files to {args.output} (package {args.package}, db {args.db}, "
              f"mcp {'on' if args.mcp else 'off'})")
        for path in files:
            print(f"  {path}")
    if not args.dry_run:
        for path, text in files.items():
            target = out / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
        if not args.json:
            print(f"Next: cd {args.output} && uv sync && uv run pytest && uv run fastapi dev")
    return 0


if __name__ == "__main__":
    sys.exit(main())
