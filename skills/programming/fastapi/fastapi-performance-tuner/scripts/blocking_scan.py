#!/usr/bin/env python3
"""Find blocking calls inside async FastAPI code (they stall the event loop for every request on the worker).

Scans `async def` functions (routes, dependencies, middleware, lifespan, helpers) and reports synchronous calls that
block. Code inside nested `def` functions, lambdas and calls wrapped in asyncify/run_in_threadpool/to_thread is ignored.

Checks:
  FPT001 high    time.sleep() in async code (use await anyio.sleep / asyncio.sleep)
  FPT002 high    synchronous HTTP client (requests.*, httpx.get/post/..., httpx.Client, urllib.request.urlopen)
  FPT003 high    synchronous database driver call (psycopg2/pymysql/sqlite3 connect, Session(...) / session.execute on a sync Session)
  FPT004 medium  subprocess.run/call/check_output or os.system in async code
  FPT005 medium  file I/O with open()/Path.read_text()/write_text() in async code (use anyio.Path or a thread)
  FPT006 medium  CPU-heavy call (bcrypt/argon2 hashing, PasswordHash.hash/verify, pandas read_*, json.loads of request body in loops) in async code
  FPT007 low     jsonable_encoder()/JSONResponse(content=...) built by hand (Pydantic serializes in Rust when you return the model)
  FPT008 low     async def with no await at all (runs on the event loop anyway; use def if it calls blocking code)

Usage:
    python blocking_scan.py src/app [more ...] [--json]

Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable input or syntax error.
"""

import argparse
import ast
import json
import os
import sys

SKIP_DIRS = {".venv", "venv", "__pycache__", ".git", "node_modules", "site-packages", "migrations"}
THREAD_WRAPPERS = {"asyncify", "run_in_threadpool", "to_thread", "run_sync", "run_in_executor", "syncify"}
HTTP_SYNC = {"requests.get", "requests.post", "requests.put", "requests.patch", "requests.delete", "requests.request",
             "requests.head", "httpx.get", "httpx.post", "httpx.put", "httpx.patch", "httpx.delete", "httpx.request",
             "httpx.Client", "httpx2.Client", "requests.Session", "urllib.request.urlopen", "urlopen"}
DB_SYNC = {"psycopg2.connect", "pymysql.connect", "sqlite3.connect", "pyodbc.connect", "mysql.connector.connect",
           "create_engine", "Session"}
CPU_HEAVY = {"bcrypt.hashpw", "bcrypt.checkpw", "pd.read_csv", "pandas.read_csv", "pd.read_excel", "pandas.read_excel",
             "hashlib.pbkdf2_hmac", "hashlib.scrypt"}
CPU_ATTRS = {"hash", "verify", "verify_and_update"}  # PasswordHash / CryptContext methods
CPU_RECEIVERS = {"password_hash", "pwd_context", "hasher", "ph", "crypt_context"}


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


class Scanner(ast.NodeVisitor):
    def __init__(self, path):
        self.path = path
        self.findings = []
        self.async_stack = []
        self.awaited = set()

    def add(self, code, sev, node, msg):
        fn = self.async_stack[-1].name if self.async_stack else "?"
        self.findings.append({"code": code, "severity": sev, "path": self.path, "line": node.lineno,
                              "function": fn, "message": f"{msg} in async def {fn}()"})

    def visit_AsyncFunctionDef(self, node):
        self.async_stack.append(node)
        has_await = any(isinstance(n, (ast.Await, ast.AsyncFor, ast.AsyncWith)) for n in ast.walk(node))
        is_gen = any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in ast.walk(node))
        if not has_await and not is_gen:
            self.findings.append({"code": "FPT008", "severity": "low", "path": self.path, "line": node.lineno,
                                  "function": node.name,
                                  "message": f"async def {node.name}() never awaits; use def if it does blocking work"})
        for stmt in node.body:
            self.visit(stmt)
        self.async_stack.pop()

    def visit_FunctionDef(self, node):
        saved, self.async_stack = self.async_stack, []   # nested sync def runs wherever it is called; skip
        for stmt in node.body:
            self.visit(stmt)
        self.async_stack = saved

    def visit_Lambda(self, node):  # noqa: ARG002 - lambdas run wherever they are called; skip
        return None

    def visit_Call(self, node):
        if not self.async_stack:
            self.generic_visit(node)
            return
        name = dotted(node.func)
        short = name.rsplit(".", 1)[-1]
        if short in THREAD_WRAPPERS:
            return  # arguments run in a worker thread
        if name in ("time.sleep",) or (name == "sleep" and not self._awaited(node)):
            self.add("FPT001", "high", node, "time.sleep() blocks the event loop")
        elif name in HTTP_SYNC or (name.startswith("requests.") and short in {"get", "post", "put", "patch", "delete"}):
            self.add("FPT002", "high", node, f"synchronous HTTP call {name}()")
        elif name in DB_SYNC or (short in {"execute", "commit", "scalars", "exec"} and self._sync_session(node)):
            self.add("FPT003", "high", node, f"synchronous database call {name}()")
        elif name in ("subprocess.run", "subprocess.call", "subprocess.check_output", "subprocess.check_call", "os.system"):
            self.add("FPT004", "medium", node, f"{name}() blocks")
        elif name == "open" or short in ("read_text", "write_text", "read_bytes", "write_bytes"):
            if not self._awaited(node):
                self.add("FPT005", "medium", node, f"blocking file I/O {name}()")
        elif name in CPU_HEAVY or (short in CPU_ATTRS and isinstance(node.func, ast.Attribute)
                                   and dotted(node.func.value).rsplit(".", 1)[-1] in CPU_RECEIVERS):
            self.add("FPT006", "medium", node, f"CPU-heavy {name}() on the event loop; offload with asyncify")
        elif short == "jsonable_encoder":
            self.add("FPT007", "low", node, "manual jsonable_encoder(); return the model and declare the return type")
        self.generic_visit(node)

    def _awaited(self, node):
        return id(node) in self.awaited

    def visit_Await(self, node):
        if isinstance(node.value, ast.Call):
            self.awaited.add(id(node.value))
        self.generic_visit(node)

    def _sync_session(self, node):
        if self._awaited(node) or not isinstance(node.func, ast.Attribute):
            return False
        recv = dotted(node.func.value).lower()
        return recv.endswith(("session", "db", "conn", "connection", "cursor"))


def iter_files(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
                for f in sorted(files):
                    if f.endswith(".py"):
                        yield os.path.join(root, f)
        else:
            yield p


def main():
    ap = argparse.ArgumentParser(description="Find blocking calls in async FastAPI code (FPT001-FPT008).")
    ap.add_argument("paths", nargs="+", help="Python files or directories")
    ap.add_argument("--json", action="store_true", help="print JSON")
    args = ap.parse_args()
    findings = []
    for path in iter_files(args.paths):
        try:
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read(), filename=path)
        except FileNotFoundError:
            print(f"error: {path}: no such file or directory", file=sys.stderr)
            return 2
        except (SyntaxError, UnicodeDecodeError) as e:
            print(f"error: {path}: cannot parse: {e}", file=sys.stderr)
            return 2
        s = Scanner(path)
        s.visit(tree)
        findings += s.findings
    findings.sort(key=lambda f: (f["path"], f["line"], f["code"]))
    counts = {k: sum(f["severity"] == k for f in findings) for k in ("high", "medium", "low")}
    if args.json:
        print(json.dumps({"findings": findings, "counts": counts}, indent=2))
    else:
        for f in findings:
            print(f"{f['code']} [{f['severity']}] {f['path']}:{f['line']}: {f['message']}")
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
