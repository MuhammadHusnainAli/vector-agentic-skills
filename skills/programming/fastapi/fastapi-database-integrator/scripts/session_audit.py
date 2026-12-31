#!/usr/bin/env python3
"""Audit FastAPI database code (SQLModel / SQLAlchemy 2.0) for session and engine lifetime bugs (static AST analysis).

Checks:
  FDB001 high    Session/AsyncSession created at module level: one session shared by every request and thread
  FDB002 high    sync Session used inside async def (session.exec/execute/commit/query not awaited): blocks the event loop
  FDB003 high    async engine with a sync driver URL, or sync engine with an async driver (asyncpg, aiosqlite, psycopg_async)
  FDB004 medium  engine created at import time (module level): not disposed at shutdown, hard to override in tests;
                 make it a scope="lifespan" dependency
  FDB005 medium  session (or a value from a session dependency) passed to BackgroundTasks.add_task: closed before the task runs
  FDB006 medium  async_sessionmaker/AsyncSession without expire_on_commit=False: attribute access after commit
                 triggers lazy IO (MissingGreenlet)
  FDB007 low     metadata.create_all() at module level: use Alembic migrations (create_all only in local/test setup)
  FDB008 low     legacy session.query(...) API: use select() (SQLAlchemy 2.0 style / SQLModel session.exec)

Usage:
    python session_audit.py src/app
    python session_audit.py src/app/db.py src/app/api --json

Exit codes: 0 no high/medium findings, 1 high/medium findings, 2 unreadable input or syntax error.
"""

import argparse
import ast
import json
import re
import sys
from pathlib import Path

SYNC_SESSION_METHODS = {"exec", "execute", "commit", "query", "get", "refresh", "flush", "scalars", "scalar", "delete",
                        "rollback", "merge"}
ASYNC_DRIVERS = re.compile(r"\+(asyncpg|aiosqlite|psycopg_async|aiomysql|asyncmy)")
SYNC_URL = re.compile(r"^(postgresql|postgres|sqlite|mysql|mssql|oracle)(\+(psycopg2|psycopg|pymysql|pyodbc|mysqldb|cx_oracle|oracledb|pysqlite))?://")
SESSION_NAMES = {"session", "db", "db_session", "sess"}


def call_name(node):
    if isinstance(node, ast.Call):
        node = node.func
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return None


def kw(call, name):
    for k in call.keywords:
        if k.arg == name:
            return k.value
    return None


def base_type(ann, aliases):
    if ann is None:
        return ""
    if isinstance(ann, ast.Name) and ann.id in aliases:
        return aliases[ann.id]
    if isinstance(ann, ast.Subscript) and call_name(ann.value) == "Annotated":
        first = ann.slice.elts[0] if isinstance(ann.slice, ast.Tuple) else ann.slice
        return ast.unparse(first)
    return ast.unparse(ann)


def audit(path, tree, aliases, findings):
    def add(code, sev, line, msg):
        findings.append({"code": code, "severity": sev, "file": path.as_posix(), "line": line, "message": msg})

    # module-level statements
    for node in tree.body:
        value = node.value if isinstance(node, (ast.Assign, ast.AnnAssign, ast.Expr)) else None
        if not isinstance(value, ast.Call):
            continue
        name = call_name(value)
        if name in ("Session", "AsyncSession") or (isinstance(value.func, ast.Call) and call_name(value.func) in ("sessionmaker", "async_sessionmaker")):
            add("FDB001", "high", node.lineno, f"{ast.unparse(value)[:60]} at module level: create sessions per request in a yield dependency")
        if name in ("create_engine", "create_async_engine"):
            add("FDB004", "medium", node.lineno, f"{name}() at import time; create it in a scope=\"lifespan\" dependency and dispose it")
        if name == "create_all":
            add("FDB007", "low", node.lineno, "metadata.create_all() at import time; use Alembic migrations")

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = call_name(node)
            if name in ("create_engine", "create_async_engine") and node.args and isinstance(node.args[0], ast.Constant) \
                    and isinstance(node.args[0].value, str):
                url = node.args[0].value
                if name == "create_async_engine" and SYNC_URL.match(url) and not ASYNC_DRIVERS.search(url):
                    add("FDB003", "high", node.lineno, f"create_async_engine with sync URL '{url}'; use +asyncpg/+aiosqlite/+psycopg")
                if name == "create_engine" and ASYNC_DRIVERS.search(url):
                    add("FDB003", "high", node.lineno, f"create_engine with async driver URL '{url}'; use create_async_engine")
            if name in ("async_sessionmaker", "AsyncSession"):
                eoc = kw(node, "expire_on_commit")
                if not (isinstance(eoc, ast.Constant) and eoc.value is False):
                    add("FDB006", "medium", node.lineno, f"{name}() without expire_on_commit=False")
            if isinstance(node.func, ast.Attribute) and node.func.attr == "query" and call_name(node.func.value) in SESSION_NAMES | {"Session"}:
                add("FDB008", "low", node.lineno, f"legacy {ast.unparse(node.func)}(); use select() with session.exec()/execute()")

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            params = node.args.args + node.args.kwonlyargs
            sync_sessions = {a.arg for a in params if re.search(r"(^|\W)Session\b", base_type(a.annotation, aliases))
                             and "AsyncSession" not in base_type(a.annotation, aliases)}
            session_params = {a.arg for a in params if "Session" in base_type(a.annotation, aliases)} | \
                             ({a.arg for a in params} & SESSION_NAMES)
            awaited = {id(n.value) for n in ast.walk(node) if isinstance(n, ast.Await)}
            for n in ast.walk(node):
                if isinstance(node, ast.AsyncFunctionDef) and isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                        and isinstance(n.func.value, ast.Name) and n.func.value.id in sync_sessions \
                        and n.func.attr in SYNC_SESSION_METHODS and id(n) not in awaited:
                    add("FDB002", "high", n.lineno,
                        f"sync session call {ast.unparse(n.func)}() inside async def {node.name}(); make the route `def` or use AsyncSession")
                if isinstance(n, ast.Call) and call_name(n) == "add_task":
                    for a in list(n.args[1:]) + [k.value for k in n.keywords]:
                        if isinstance(a, ast.Name) and a.id in session_params:
                            add("FDB005", "medium", n.lineno,
                                f"{node.name}() passes session '{a.id}' to a background task; pass IDs and open a new session in the task")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="Python files or directories")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    trees = []
    try:
        for p in args.paths:
            path = Path(p)
            if not path.exists():
                raise FileNotFoundError(p)
            for f in (sorted(path.rglob("*.py")) if path.is_dir() else [path]):
                if ".venv" not in f.parts and "__pycache__" not in f.parts:
                    trees.append((f, ast.parse(f.read_text(encoding="utf-8"), filename=str(f))))
    except FileNotFoundError as e:
        print(f"error: no such file or directory: {e}", file=sys.stderr)
        return 2
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"error: cannot parse: {e}", file=sys.stderr)
        return 2

    aliases = {}
    for _, tree in trees:
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                    and isinstance(node.value, ast.Subscript) and call_name(node.value.value) == "Annotated":
                aliases[node.targets[0].id] = base_type(node.value, {})

    findings = []
    for f, tree in trees:
        audit(f, tree, aliases, findings)
    findings.sort(key=lambda x: (x["file"], x["line"], x["code"]))
    counts = {s: sum(1 for x in findings if x["severity"] == s) for s in ("high", "medium", "low")}
    if args.json:
        print(json.dumps({"findings": findings, "counts": counts}, indent=2))
    else:
        for x in findings:
            print(f"{x['code']} [{x['severity']}] {x['file']}:{x['line']}: {x['message']}")
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
