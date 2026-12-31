#!/usr/bin/env python3
"""Find FastAPI routes that no test calls.

Reads the application code statically (no imports): FastAPI()/APIRouter(prefix=...) assignments, route decorators
(@app.get, @router.post, @router.websocket, @router.api_route(methods=[...])) and include_router(..., prefix=...)
calls across modules, and builds the full path of every route. Then scans the test files for client calls such as
client.get("/items/1"), ac.post(f"/items/{item.id}"), client.request("PATCH", ...), client.stream("GET", ...) and
client.websocket_connect("/ws"), and matches them against the route templates.

Reports:
  FTS001 high  route with no matching test call

Usage:
    python route_test_gap.py src/app tests [--min 80] [--json]
    python route_test_gap.py src/app/main.py src/app/api tests/api --tests-from 2

The last positional path is the tests directory unless --tests-from N says that paths from index N on are tests.

Exit codes: 0 coverage >= --min (default 80), 1 below --min, 2 bad input (missing path, syntax error, no routes).
"""

import argparse
import ast
import json
import os
import re
import sys

SKIP_DIRS = {".venv", "venv", "__pycache__", "node_modules", ".git", ".tox", "build", "dist"}
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}
PLACEHOLDER = "\x00"


def iter_files(path):
    if os.path.isdir(path):
        for root, dirs, files in os.walk(path):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for f in sorted(files):
                if f.endswith(".py"):
                    yield os.path.join(root, f).replace(os.sep, "/")
    elif os.path.isfile(path):
        yield path
    else:
        raise FileNotFoundError(path)


def module_key(path):
    base = os.path.splitext(os.path.basename(path))[0]
    if base == "__init__":
        base = os.path.basename(os.path.dirname(path))
    return base


def kw(call, name):
    for k in call.keywords:
        if k.arg == name:
            return k.value
    return None


def const_str(node, default=""):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else default


def ctor_name(call):
    f = call.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None


class AppModule:
    """Routers, routes and include_router edges of one application module."""

    def __init__(self, path, tree):
        self.path, self.key = path, module_key(path)
        self.routers = {}      # var -> prefix
        self.apps = set()
        self.routes = []       # (var, method, path, line)
        self.includes = []     # (parent_var, child_ref, prefix)
        self.imports = {}      # local name -> (module basename, original name or None for module import)
        self.parse(tree)

    def parse(self, tree):
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                mod = (node.module or "").split(".")[-1]
                for a in node.names:
                    # "from app.api.routers import items" imports a module; "from .items import router" imports a name
                    self.imports[a.asname or a.name] = (mod, a.name)
            elif isinstance(node, ast.Import):
                for a in node.names:
                    self.imports[a.asname or a.name.split(".")[-1]] = (a.name.split(".")[-1], None)
            elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                name = ctor_name(node.value)
                for t in node.targets:
                    if not isinstance(t, ast.Name):
                        continue
                    if name == "APIRouter":
                        self.routers[t.id] = const_str(kw(node.value, "prefix"))
                    elif name == "FastAPI":
                        self.apps.add(t.id)
                        self.routers[t.id] = ""
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in node.decorator_list:
                    if not (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and isinstance(d.func.value, ast.Name)):
                        continue
                    attr, var = d.func.attr, d.func.value.id
                    path = const_str(d.args[0]) if d.args else const_str(kw(d, "path"))
                    if attr in HTTP_METHODS:
                        self.routes.append((var, attr.upper(), path, node.lineno))
                    elif attr == "websocket":
                        self.routes.append((var, "WS", path, node.lineno))
                    elif attr == "api_route":
                        methods = kw(d, "methods")
                        names = [const_str(e).upper() for e in methods.elts] if isinstance(methods, (ast.List, ast.Tuple)) else ["GET"]
                        for m in names:
                            self.routes.append((var, m, path, node.lineno))
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "include_router" \
                    and isinstance(node.func.value, ast.Name) and node.args:
                self.includes.append((node.func.value.id, node.args[0], const_str(kw(node, "prefix"))))

    def resolve(self, ref):
        """Map an include_router() argument to a (module key, var) router id."""
        if isinstance(ref, ast.Name):
            if ref.id in self.routers:
                return (self.key, ref.id)
            if ref.id in self.imports:
                mod, orig = self.imports[ref.id]
                return (mod, orig) if orig else None
        if isinstance(ref, ast.Attribute) and isinstance(ref.value, ast.Name):
            alias = ref.value.id
            mod = self.imports.get(alias, (alias, None))
            # "from app.api.routers import items" -> items.router ; "import app.api.routers.items as items"
            target = mod[1] if mod[1] else mod[0]
            return (target, ref.attr)
        return None


def build_routes(modules):
    prefixes = {}
    for m in modules:
        for var, prefix in m.routers.items():
            prefixes[(m.key, var)] = prefix
    children = {}
    included = set()
    for m in modules:
        for parent, ref, prefix in m.includes:
            child = m.resolve(ref)
            if child is None or child not in prefixes:
                continue
            children.setdefault((m.key, parent), []).append((child, prefix))
            included.add(child)
    roots = [(m.key, a) for m in modules for a in m.apps]
    full = {}

    def walk(node, base, seen):
        full.setdefault(node, set()).add(base + prefixes.get(node, ""))
        for child, inc_prefix in children.get(node, []):
            if child not in seen:
                walk(child, base + prefixes.get(node, "") + inc_prefix, seen | {child})

    for r in roots:
        walk(r, "", {r})
    for node in prefixes:                       # routers never included anywhere: use their own prefix
        if node not in full and node not in included:
            full[node] = {prefixes[node]}
    routes = []
    for m in modules:
        for var, method, path, line in m.routes:
            for base in sorted(full.get((m.key, var), {prefixes.get((m.key, var), "")})):
                routes.append({"method": method, "path": normalise(base + path), "file": m.path, "line": line})
    uniq = {(r["method"], r["path"]): r for r in routes}
    return sorted(uniq.values(), key=lambda r: (r["path"], r["method"]))


def normalise(path):
    path = re.sub(r"^https?://[^/]+", "", path).split("?")[0].split("#")[0]
    path = "/" + path.lstrip("/")
    return path.rstrip("/") or "/"


def template_regex(path):
    out, pos = "", 0
    for m in re.finditer(r"\{([^}:]+)(:path)?\}", path):
        out += re.escape(path[pos:m.start()]) + (".+" if m.group(2) else "[^/]+")
        pos = m.end()
    return re.compile("^" + out + re.escape(path[pos:]) + "$")


def literal(node):
    """Return a path string from a str constant or f-string (formatted parts become a placeholder segment)."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else PLACEHOLDER for v in node.values)
    return None


def test_calls(path, tree):
    calls, dynamic = [], 0
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        attr = node.func.attr
        if attr in HTTP_METHODS and node.args:
            method, target = attr.upper(), node.args[0]
        elif attr in ("request", "stream") and len(node.args) >= 2:
            method, target = const_str(node.args[0]).upper(), node.args[1]
        elif attr == "websocket_connect" and node.args:
            method, target = "WS", node.args[0]
        else:
            continue
        text = literal(target)
        if text is None:
            dynamic += 1
            continue
        if not text.startswith(("/", "http", PLACEHOLDER)):
            continue
        calls.append((method, normalise(text).replace(PLACEHOLDER, "x0x")))
    return calls, dynamic


def main():
    ap = argparse.ArgumentParser(description="Report FastAPI routes that no test calls.")
    ap.add_argument("paths", nargs="+", help="application paths, then the tests path (last)")
    ap.add_argument("--tests-from", type=int, default=None, help="index of the first tests path (default: last path)")
    ap.add_argument("--min", type=float, default=80.0, help="minimum percentage of routes with a test (default 80)")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    args = ap.parse_args()
    if len(args.paths) < 2:
        ap.error("give at least one application path and one tests path")
    split = args.tests_from if args.tests_from is not None else len(args.paths) - 1
    app_paths, test_paths = args.paths[:split], args.paths[split:]

    modules, calls, dynamic = [], [], 0
    try:
        for p in app_paths:
            for f in iter_files(p):
                with open(f, encoding="utf-8") as fh:
                    modules.append(AppModule(f, ast.parse(fh.read(), filename=f)))
        for p in test_paths:
            for f in iter_files(p):
                with open(f, encoding="utf-8") as fh:
                    c, d = test_calls(f, ast.parse(fh.read(), filename=f))
                calls += c
                dynamic += d
    except FileNotFoundError as e:
        print(f"error: no such file or directory: {e}", file=sys.stderr)
        sys.exit(2)
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)

    routes = build_routes(modules)
    if not routes:
        print("error: no FastAPI routes found in the application paths", file=sys.stderr)
        sys.exit(2)
    for r in routes:
        rx = template_regex(r["path"])
        methods = {r["method"]} | ({"HEAD"} if r["method"] == "GET" else set())
        r["tested"] = any(m in methods and rx.match(p) for m, p in calls)
    tested = sum(r["tested"] for r in routes)
    pct = 100.0 * tested / len(routes)
    if args.json:
        print(json.dumps({"routes": routes, "tested": tested, "total": len(routes), "percent": round(pct, 1),
                          "dynamic_calls_skipped": dynamic}, indent=2))
    else:
        for r in routes:
            if not r["tested"]:
                print(f"FTS001 [high] {r['file']}:{r['line']}: {r['method']} {r['path']} has no test")
        print(f"Covered {tested}/{len(routes)} routes ({pct:.1f}%), minimum {args.min:g}%"
              + (f"; {dynamic} test call(s) with non-literal URLs skipped" if dynamic else ""))
    sys.exit(0 if pct >= args.min else 1)


if __name__ == "__main__":
    main()
