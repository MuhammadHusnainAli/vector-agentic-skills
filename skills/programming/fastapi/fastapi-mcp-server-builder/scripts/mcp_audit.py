#!/usr/bin/env python3
"""Audit FastAPI + MCP server code (FastAPI app.mcp(), FastMCP, official MCP SDK MCPServer) for wiring and security bugs.

Static AST analysis; nothing is imported or executed.

Checks:
  FMC001 high    tool parameter uses only FastAPI Depends(): FastMCP does not run it (error, or a client-supplied value)
  FMC002 medium  app.mcp() without auth=: every tool is public (low for a standalone FastMCP()/MCPServer())
  FMC003 high    StaticTokenVerifier used outside tests
  FMC004 high    MCP ASGI app mounted without its lifespan / session_manager.run(): first request fails
  FMC005 high    app.mount("/", ...) before routes are declared on the same app: those routes are unreachable
  FMC006 medium  tool without a docstring: the model gets no description
  FMC007 medium  tool parameter or return value without a type hint
  FMC008 medium  FastMCP.from_fastapi() without route_maps: write endpoints become tools
  FMC009 medium  CORSMiddleware on the whole app together with FastMCP auth: conflicts with OAuth discovery routes
  FMC010 high    @mcp.custom_route() on the server returned by app.mcp(): FastAPI never serves it
  FMC011 low     streamable_http_app() without transport_security=: only localhost Host headers accepted (421)
  FMC012 medium  print() to stdout in a server run over stdio: corrupts the JSON-RPC stream

Usage:
    python mcp_audit.py src/app/ [more files or dirs ...] [--json]

Exit codes: 0 no high/medium findings, 1 high/medium findings, 2 unreadable input or syntax error.
"""

import argparse
import ast
import json
import os
import sys

SKIP_DIRS = {".venv", "venv", "__pycache__", "node_modules", ".git", ".tox", "build", "dist"}
ROUTE_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "api_route", "websocket"}
FASTAPI_DEPENDS_MODULES = {"fastapi", "fastapi.params"}
FASTMCP_DEPENDS_MODULES = {"fastmcp.dependencies", "fastmcp"}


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


def is_test_path(path):
    name = os.path.basename(path)
    return name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py"


def kw(call, name):
    for k in call.keywords:
        if k.arg == name:
            return k.value
    return None


def call_name(node):
    """'FastMCP' for FastMCP(...), 'mcp' for app.mcp(...), 'from_fastapi' for FastMCP.from_fastapi(...)."""
    if not isinstance(node, ast.Call):
        return None
    f = node.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return None


def base_name(node):
    while isinstance(node, ast.Attribute):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


class Audit:
    def __init__(self, path, tree, source):
        self.path, self.tree, self.source = path, tree, source
        self.findings = []
        self.fastapi_depends, self.fastmcp_depends = set(), set()
        self.native_servers, self.servers, self.apps = set(), set(), set()
        self.aliases = {}  # name -> annotation expr of module-level type aliases

    def add(self, code, sev, node, msg):
        self.findings.append({"code": code, "severity": sev, "path": self.path, "line": getattr(node, "lineno", 0), "message": msg})

    # ---------------------------------------------------------------- collection
    def collect(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                for a in node.names:
                    if a.name == "Depends":
                        if node.module in FASTAPI_DEPENDS_MODULES:
                            self.fastapi_depends.add(a.asname or a.name)
                        elif node.module in FASTMCP_DEPENDS_MODULES:
                            self.fastmcp_depends.add(a.asname or a.name)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                value = node.value
                names = [t.id for t in targets if isinstance(t, ast.Name)]
                if value is None or not names:
                    continue
                cn = call_name(value)
                if cn == "mcp" and isinstance(value.func, ast.Attribute):
                    self.native_servers.update(names)
                    self.servers.update(names)
                elif cn in ("FastMCP", "MCPServer", "from_fastapi", "from_openapi"):
                    self.servers.update(names)
                elif cn == "FastAPI":
                    self.apps.update(names)
                if isinstance(value, ast.Subscript) and isinstance(value.value, ast.Name) and value.value.id == "Annotated":
                    for n in names:
                        self.aliases[n] = value
            elif isinstance(node, ast.TypeAlias) if hasattr(ast, "TypeAlias") else False:
                if isinstance(node.name, ast.Name):
                    self.aliases[node.name.id] = node.value
        if not self.apps:
            self.apps.add("app")

    # ---------------------------------------------------------------- helpers
    def is_depends(self, node, names):
        if not isinstance(node, ast.Call):
            return False
        f = node.func
        if isinstance(f, ast.Name):
            return f.id in names
        return False

    def annotated_markers(self, ann):
        """Return the metadata expressions of an Annotated[...] annotation (resolving one level of alias)."""
        if isinstance(ann, ast.Name) and ann.id in self.aliases:
            ann = self.aliases[ann.id]
        if isinstance(ann, ast.Subscript) and isinstance(ann.value, ast.Name) and ann.value.id == "Annotated":
            sl = ann.slice
            if isinstance(sl, ast.Tuple):
                return sl.elts[1:]
        return []

    def is_tool(self, fn):
        for d in fn.decorator_list:
            target = d.func if isinstance(d, ast.Call) else d
            if isinstance(target, ast.Attribute) and target.attr == "tool" and isinstance(target.value, ast.Name):
                return True
        return False

    # ---------------------------------------------------------------- checks
    def check_tools(self):
        for fn in ast.walk(self.tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not self.is_tool(fn):
                continue
            if not ast.get_docstring(fn):
                self.add("FMC006", "medium", fn, f"tool {fn.name}() has no docstring; the model gets no description")
            args = fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs
            defaults = dict(zip([a.arg for a in (fn.args.posonlyargs + fn.args.args)][::-1], fn.args.defaults[::-1]))
            defaults.update({a.arg: d for a, d in zip(fn.args.kwonlyargs, fn.args.kw_defaults) if d is not None})
            missing = []
            for a in args:
                if a.arg in ("self", "cls"):
                    continue
                markers = self.annotated_markers(a.annotation) if a.annotation is not None else []
                default = defaults.get(a.arg)
                fastapi_dep = any(self.is_depends(m, self.fastapi_depends) for m in markers) or self.is_depends(default, self.fastapi_depends)
                mcp_dep = any(self.is_depends(m, self.fastmcp_depends) for m in markers) or self.is_depends(default, self.fastmcp_depends)
                if fastapi_dep and not mcp_dep:
                    self.add("FMC001", "high", a, f"tool {fn.name}() parameter '{a.arg}' uses only FastAPI Depends(); "
                             "add fastmcp.dependencies.Depends to the Annotated metadata or read identity from get_access_token()")
                if a.annotation is None:
                    missing.append(a.arg)
            if missing:
                self.add("FMC007", "medium", fn, f"tool {fn.name}() parameter(s) without type hints: {', '.join(missing)}")
            if fn.returns is None:
                self.add("FMC007", "medium", fn, f"tool {fn.name}() has no return type; add one for structured output")

    def check_calls(self):
        test = is_test_path(self.path)
        has_fastmcp_auth = False
        cors_nodes, stdio_run, prints = [], False, []
        mounted_vars, mount_calls = {}, []
        http_app_vars = {}
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Name) and node.id == "StaticTokenVerifier" and not test:
                self.add("FMC003", "high", node, "StaticTokenVerifier accepts fixed tokens; use JWTVerifier, introspection or an OAuth provider outside tests")
            if not isinstance(node, ast.Call):
                continue
            cn = call_name(node)
            f = node.func
            if cn == "mcp" and isinstance(f, ast.Attribute) and base_name(f) in self.apps:
                if kw(node, "auth") is None:
                    if not test:
                        self.add("FMC002", "medium", node, "app.mcp() without auth=: FastAPI dependencies do not protect MCP tools, so every tool is public")
                else:
                    has_fastmcp_auth = True
            elif cn == "FastMCP" and isinstance(f, ast.Name):
                if kw(node, "auth") is not None:
                    has_fastmcp_auth = True
                elif not test:
                    self.add("FMC002", "low", node, "FastMCP() without auth=: fine for stdio, public if served over HTTP")
            elif cn == "MCPServer" and isinstance(f, ast.Name):
                if kw(node, "token_verifier") is None and not test:
                    self.add("FMC002", "low", node, "MCPServer() without token_verifier=/auth=: public if served over HTTP")
            elif cn == "from_fastapi" and kw(node, "route_maps") is None:
                self.add("FMC008", "medium", node, "FastMCP.from_fastapi() without route_maps: POST/PUT/PATCH/DELETE endpoints become tools; "
                         "exclude them with RouteMap(..., mcp_type=MCPType.EXCLUDE) or write curated tools")
            elif cn == "streamable_http_app" and kw(node, "transport_security") is None:
                self.add("FMC011", "low", node, "streamable_http_app() without transport_security=: only localhost Host headers are accepted (421 behind a real hostname)")
            elif cn == "add_middleware" and node.args and isinstance(node.args[0], ast.Name) and node.args[0].id == "CORSMiddleware":
                cors_nodes.append(node)
            elif cn == "run" and isinstance(f, ast.Attribute) and base_name(f) in self.servers:
                transport = kw(node, "transport") or (node.args[0] if node.args else None)
                if transport is None or (isinstance(transport, ast.Constant) and transport.value == "stdio"):
                    stdio_run = True
            elif cn == "print" and isinstance(f, ast.Name) and kw(node, "file") is None:
                prints.append(node)
            elif cn == "mount" and isinstance(f, ast.Attribute) and len(node.args) >= 2:
                mount_calls.append(node)
        # variables holding MCP ASGI apps
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Assign) and call_name(node.value) in ("http_app", "streamable_http_app"):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        http_app_vars[t.id] = call_name(node.value)
        src = self.source
        for m in mount_calls:
            target = m.args[1]
            kind = None
            if isinstance(target, ast.Call) and call_name(target) in ("http_app", "streamable_http_app"):
                kind = call_name(target)
            elif isinstance(target, ast.Name) and target.id in http_app_vars:
                kind = http_app_vars[target.id]
            if kind == "streamable_http_app" and "session_manager.run" not in src:
                self.add("FMC004", "high", m, "streamable_http_app() mounted but session_manager.run() is never entered in the host lifespan "
                         "(RuntimeError: Task group is not initialized)")
            elif kind == "http_app":
                var = target.id if isinstance(target, ast.Name) else None
                if not (var and f"{var}.lifespan" in src) and "combine_lifespans" not in src:
                    self.add("FMC004", "high", m, "FastMCP http_app() mounted without passing its lifespan to FastAPI "
                             "(FastAPI(lifespan=mcp_app.lifespan) or combine_lifespans)")
            first = m.args[0]
            app = base_name(m.func)
            if isinstance(first, ast.Constant) and first.value in ("/", "") and m in self.module_level_calls():
                later = self.routes_after(app, m.lineno)
                if later:
                    self.add("FMC005", "high", m, f"{app}.mount('/') at line {m.lineno} matches every path; "
                             f"routes declared after it (line {later}) are unreachable: mount last")
        if cors_nodes and has_fastmcp_auth:
            for c in cors_nodes:
                self.add("FMC009", "medium", c, "CORSMiddleware on the whole app with FastMCP auth can break OAuth discovery/OPTIONS; "
                         "put browser-facing endpoints in a sub-app with its own CORS")
        if stdio_run:
            for p in prints:
                self.add("FMC012", "medium", p, "print() writes to stdout, which carries JSON-RPC over stdio; log to stderr instead")

    def module_level_calls(self):
        calls = []
        for stmt in self.tree.body:
            if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
                calls.append(stmt.value)
        return calls

    def routes_after(self, app, lineno):
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.lineno > lineno:
                for d in node.decorator_list:
                    t = d.func if isinstance(d, ast.Call) else d
                    if isinstance(t, ast.Attribute) and t.attr in ROUTE_METHODS and base_name(t) == app:
                        return node.lineno
            if isinstance(node, ast.Call) and getattr(node, "lineno", 0) > lineno and call_name(node) in ("include_router", "add_api_route") \
                    and base_name(node.func) == app:
                return node.lineno
        return None

    def check_custom_routes(self):
        for fn in ast.walk(self.tree):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in fn.decorator_list:
                    t = d.func if isinstance(d, ast.Call) else d
                    if isinstance(t, ast.Attribute) and t.attr == "custom_route" and base_name(t) in self.native_servers:
                        self.add("FMC010", "high", d, f"@{base_name(t)}.custom_route() on the server from app.mcp(): FastAPI registered the "
                                 "MCP routes already and never serves this one; use @app.get() instead")

    def run(self):
        self.collect()
        self.check_tools()
        self.check_calls()
        self.check_custom_routes()
        return self.findings


def main():
    ap = argparse.ArgumentParser(description="Audit FastAPI MCP server code.")
    ap.add_argument("paths", nargs="+", help="Python files or directories")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    args = ap.parse_args()

    findings, errors = [], 0
    for path in iter_files(args.paths):
        try:
            with open(path, encoding="utf-8") as fh:
                source = fh.read()
            tree = ast.parse(source, filename=path)
        except (OSError, SyntaxError, UnicodeDecodeError) as e:
            print(f"error: {path}: {e}", file=sys.stderr)
            errors += 1
            continue
        findings += Audit(path, tree, source).run()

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
