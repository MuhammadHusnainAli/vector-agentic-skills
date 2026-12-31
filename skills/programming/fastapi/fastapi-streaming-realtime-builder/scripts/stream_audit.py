#!/usr/bin/env python3
"""Audit FastAPI streaming, SSE, JSON Lines, WebSocket and BackgroundTasks code for common production bugs.

Static AST analysis; nothing is imported or executed.

Checks:
  FSR001 medium  hand-framed "data: ..." strings yielded into a stream: use fastapi.sse.EventSourceResponse / ServerSentEvent
  FSR002 medium  StreamingResponse with media_type="text/event-stream": no keep-alive pings or anti-buffering header
  FSR003 high    blocking call (time.sleep, requests, urllib, sync DB connect, subprocess) inside an async generator / async stream
  FSR004 medium  `while True` in a streaming endpoint with no disconnect check, break or return
  FSR005 high    streaming endpoint uses a dependency with scope="function": the resource is released before streaming
  FSR006 high    WebSocket receive loop without WebSocketDisconnect handling
  FSR007 low     BackgroundTasks.add_task() given a request-scoped session object instead of an ID

Usage:
    python stream_audit.py src/app/ [more files or dirs ...] [--json]

Exit codes: 0 no high/medium findings, 1 high/medium findings, 2 unreadable input or syntax error.
"""

import argparse
import ast
import json
import os
import sys

SKIP_DIRS = {".venv", "venv", "__pycache__", "node_modules", ".git", ".tox", "build", "dist"}
ROUTE_METHODS = {"get", "post", "put", "patch", "delete", "api_route"}
STREAM_CLASSES = {"StreamingResponse", "EventSourceResponse"}
BLOCKING = {
    ("time", "sleep"), ("requests", "*"), ("urllib.request", "urlopen"), ("urllib", "urlopen"),
    ("subprocess", "run"), ("subprocess", "call"), ("subprocess", "check_output"),
    ("psycopg2", "connect"), ("sqlite3", "connect"), ("pymysql", "connect"), ("pyodbc", "connect"),
    ("httpx", "get"), ("httpx", "post"), ("httpx", "put"), ("httpx", "delete"), ("httpx", "request"),
}
RECEIVE_METHODS = {"receive", "receive_text", "receive_json", "receive_bytes", "iter_text", "iter_json", "iter_bytes"}


def iter_files(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
                for f in sorted(files):
                    if f.endswith(".py"):
                        yield os.path.join(root, f).replace(os.sep, "/")
        else:
            yield p


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def kw(call, name):
    for k in getattr(call, "keywords", []):
        if k.arg == name:
            return k.value
    return None


def own_nodes(fn):
    """Walk a function body without descending into nested function definitions."""
    stack = [n for n in fn.body if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    while stack:
        node = stack.pop()
        yield node
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                stack.append(child)


def has_yield(fn):
    return any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in own_nodes(fn))


def route_decorator(fn):
    for d in fn.decorator_list:
        if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in ROUTE_METHODS | {"websocket"}:
            return d
    return None


def string_prefix(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
        v = node.value.decode(errors="ignore") if isinstance(node.value, bytes) else node.value
        return v
    if isinstance(node, ast.JoinedStr) and node.values and isinstance(node.values[0], ast.Constant):
        return str(node.values[0].value)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "encode":
        return string_prefix(node.func.value)
    if isinstance(node, ast.BinOp):
        return string_prefix(node.left)
    return ""


class Audit:
    def __init__(self, path, tree):
        self.path, self.tree = path, tree
        self.findings = []
        self.imports = {}           # local name -> module path ("time", "requests", "urllib.request.urlopen")
        self.function_scoped = set()  # alias names / dependency functions declared with scope="function"

    def add(self, code, sev, node, msg):
        self.findings.append({"code": code, "severity": sev, "path": self.path, "line": getattr(node, "lineno", 0), "message": msg})

    def collect(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    self.imports[(a.asname or a.name).split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
            elif isinstance(node, ast.ImportFrom) and node.module:
                for a in node.names:
                    self.imports[a.asname or a.name] = f"{node.module}.{a.name}"
            elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Subscript):
                if self.function_scoped_depends(node.value):
                    for t in node.targets:
                        if isinstance(t, ast.Name):
                            self.function_scoped.add(t.id)

    def function_scoped_depends(self, node):
        for n in ast.walk(node):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "Depends":
                scope = kw(n, "scope")
                if isinstance(scope, ast.Constant) and scope.value == "function":
                    return True
        return False

    def blocking_name(self, call):
        name = dotted(call.func)
        if not name:
            return None
        head, _, rest = name.partition(".")
        resolved = self.imports.get(head, head)
        full = f"{resolved}.{rest}" if rest else resolved
        for mod, fn in BLOCKING:
            if fn == "*" and (full == mod or full.startswith(mod + ".")) and full != mod:
                return name
            if full == f"{mod}.{fn}":
                return name
        return None

    def check_function(self, fn):
        deco = route_decorator(fn)
        is_ws = deco is not None and deco.func.attr == "websocket"
        rc = kw(deco, "response_class") if deco is not None else None
        rc_name = dotted(rc) if rc is not None else None
        streaming_route = deco is not None and not is_ws and (has_yield(fn) or (rc_name or "").split(".")[-1] in STREAM_CLASSES)
        async_gen = isinstance(fn, ast.AsyncFunctionDef) and has_yield(fn)

        for node in own_nodes(fn):
            if isinstance(node, (ast.Yield, ast.YieldFrom)) and node.value is not None:
                text = string_prefix(node.value)
                if text.startswith("data:") or "\ndata:" in text or text.startswith("event:"):
                    self.add("FSR001", "medium", node, f"{fn.name}() yields a hand-framed SSE string; return ServerSentEvent(...) "
                             "with response_class=EventSourceResponse (JSON encoding, line splitting, pings, no-buffering header)")
            if (async_gen or (streaming_route and isinstance(fn, ast.AsyncFunctionDef))) and isinstance(node, ast.Call):
                b = self.blocking_name(node)
                if b:
                    self.add("FSR003", "high", node, f"blocking call {b}() inside async stream {fn.name}(): it freezes every "
                             "connection on this worker; use the async equivalent or a def generator")
        if streaming_route or async_gen:
            for node in own_nodes(fn):
                if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True:
                    body = [n for stmt in node.body for n in ast.walk(stmt)]
                    exits = any(isinstance(n, (ast.Break, ast.Return)) for n in body)
                    checks = any(isinstance(n, ast.Attribute) and n.attr == "is_disconnected" for n in body)
                    if not exits and not checks:
                        self.add("FSR004", "medium", node, f"`while True` in streaming {fn.name}() never checks "
                                 "`await request.is_disconnected()` and never breaks: it can run after the client left")
        if streaming_route:
            args = fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs
            defaults = list(fn.args.defaults) + [d for d in fn.args.kw_defaults if d is not None]
            for a in args:
                ann = a.annotation
                if isinstance(ann, ast.Name) and ann.id in self.function_scoped or ann is not None and self.function_scoped_depends(ann):
                    self.add("FSR005", "high", a, f"streaming {fn.name}() parameter '{a.arg}' uses a dependency with scope=\"function\": "
                             "it is cleaned up before the stream starts; use the default request scope")
            for d in defaults:
                if self.function_scoped_depends(d):
                    self.add("FSR005", "high", d, f"streaming {fn.name}() uses Depends(..., scope=\"function\"): released before streaming")
        ws_param = any(isinstance(a.annotation, ast.Name) and a.annotation.id == "WebSocket" for a in fn.args.args)
        if is_ws or ws_param:
            receives = [n for n in own_nodes(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                        and n.func.attr in RECEIVE_METHODS]
            loops = [n for n in own_nodes(fn) if isinstance(n, (ast.While, ast.AsyncFor))]
            handled = any(isinstance(n, ast.ExceptHandler) and n.type is not None and any(
                isinstance(x, (ast.Name, ast.Attribute)) and (dotted(x) or "").split(".")[-1] in ("WebSocketDisconnect", "Exception", "BaseException")
                for x in ast.walk(n.type)) for n in own_nodes(fn))
            if receives and loops and not handled:
                self.add("FSR006", "high", fn, f"WebSocket handler {fn.name}() loops on receive without handling WebSocketDisconnect: "
                         "disconnects raise, skip cleanup and log as errors")
        if deco is not None:
            session_params = set()
            for a in fn.args.args + fn.args.kwonlyargs:
                text = ast.unparse(a.annotation) if a.annotation is not None else ""
                if "Session" in text or a.arg in ("db", "session"):
                    session_params.add(a.arg)
            for node in own_nodes(fn):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_task":
                    for arg in node.args[1:] + [k.value for k in node.keywords]:
                        if isinstance(arg, ast.Name) and arg.id in session_params:
                            self.add("FSR007", "low", node, f"add_task() receives '{arg.id}', a request-scoped session that is closed "
                                     "when the task runs; pass IDs and open a new session in the task")

    def check_calls(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call) and (dotted(node.func) or "").split(".")[-1] == "StreamingResponse":
                mt = kw(node, "media_type")
                if isinstance(mt, ast.Constant) and isinstance(mt.value, str) and mt.value.startswith("text/event-stream"):
                    self.add("FSR002", "medium", node, "StreamingResponse(media_type='text/event-stream'): use "
                             "response_class=EventSourceResponse (keep-alive pings, Cache-Control, X-Accel-Buffering)")
            if isinstance(node, ast.ClassDef) and any((dotted(b) or "").endswith("StreamingResponse") for b in node.bases):
                for stmt in node.body:
                    if isinstance(stmt, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "media_type" for t in stmt.targets) \
                            and isinstance(stmt.value, ast.Constant) and str(stmt.value.value).startswith("text/event-stream"):
                        self.add("FSR002", "medium", stmt, f"{node.name} streams text/event-stream through StreamingResponse; use EventSourceResponse")

    def run(self):
        self.collect()
        for fn in ast.walk(self.tree):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.check_function(fn)
        self.check_calls()
        return self.findings


def main():
    ap = argparse.ArgumentParser(description="Audit FastAPI streaming and WebSocket code.")
    ap.add_argument("paths", nargs="+", help="Python files or directories")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    args = ap.parse_args()
    findings, errors = [], 0
    for path in iter_files(args.paths):
        try:
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read(), filename=path)
        except (OSError, SyntaxError, UnicodeDecodeError) as e:
            print(f"error: {path}: {e}", file=sys.stderr)
            errors += 1
            continue
        findings += Audit(path, tree).run()
    findings.sort(key=lambda f: (f["path"], f["line"], f["code"]))
    if args.json:
        print(json.dumps(findings, indent=2))
    else:
        for f in findings:
            print(f"{f['code']} [{f['severity']}] {f['path']}:{f['line']}: {f['message']}")
        counts = {s: sum(1 for f in findings if f["severity"] == s) for s in ("high", "medium", "low")}
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    if errors:
        sys.exit(2)
    sys.exit(1 if any(f["severity"] in ("high", "medium") for f in findings) else 0)


if __name__ == "__main__":
    main()
