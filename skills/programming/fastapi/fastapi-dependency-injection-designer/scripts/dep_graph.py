#!/usr/bin/env python3
"""Print the FastAPI dependency graph of a codebase and flag dependency-injection mistakes (static AST analysis).

Resolves Depends()/Security() in parameter defaults, in Annotated[...] metadata and in module-level aliases
(UserDep = Annotated[User, Depends(get_user)]), then walks each route's dependency tree.

Checks:
  FDI001 high    scope="lifespan" dependency that depends on a non-lifespan dependency (FastAPI raises
                 DependencyScopeError when the routes are built)
  FDI002 high    yield dependency catches Exception/BaseException (or bare except) around yield without re-raising:
                 the app's exception handlers never see the error and the client gets a misleading response
  FDI003 high    blocking call (time.sleep, requests.*, urlopen, subprocess, sync DB drivers) inside an async def
                 route or dependency: stalls the event loop for every request
  FDI004 medium  same dependency given max_concurrency= in several Depends() calls: each call site gets its own limit;
                 declare one Annotated alias and reuse it
  FDI005 medium  request-scoped dependency value (yield dependency) passed to BackgroundTasks.add_task: its cleanup
                 has already run when the task executes; pass IDs and open a new resource in the task
  FDI006 medium  app.state / request.app.state used in a route or dependency: use a lifespan dependency instead
  FDI007 medium  @app.on_event("startup"/"shutdown") is deprecated: use lifespan dependencies
  FDI008 low     Depends()/Security() as a parameter default instead of an Annotated alias
  FDI009 low     class passed straight to Depends(SomeClass): prefer a factory function that receives its own dependencies

Usage:
    python dep_graph.py src/app                 # graph + findings
    python dep_graph.py src/app --no-graph      # findings only
    python dep_graph.py main.py --json

Exit codes: 0 no high/medium findings, 1 high/medium findings, 2 unreadable input or syntax error.
"""

import argparse
import ast
import json
import sys
from pathlib import Path

ROUTE_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "api_route", "websocket"}
BLOCKING = {
    ("time", "sleep"), ("requests", "get"), ("requests", "post"), ("requests", "put"), ("requests", "patch"),
    ("requests", "delete"), ("requests", "request"), ("request", "urlopen"), ("urllib", "urlopen"),
    ("subprocess", "run"), ("subprocess", "check_output"), ("subprocess", "call"), ("psycopg2", "connect"),
    ("sqlite3", "connect"), ("pymysql", "connect"), ("httpx", "get"), ("httpx", "post"), ("httpx2", "get"),
    ("httpx2", "post"), ("boto3", "client"),
}
SEV = {"low": 0, "medium": 1, "high": 2}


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


def depends_calls(node):
    """Depends/Security calls inside an annotation or default expression."""
    if node is None:
        return []
    return [n for n in ast.walk(node) if isinstance(n, ast.Call) and call_name(n) in ("Depends", "Security")]


class Dep:
    def __init__(self, call, alias=None):
        self.call = call
        self.target = call_name(call.args[0]) if call.args else None
        scope = kw(call, "scope")
        self.scope = scope.value if isinstance(scope, ast.Constant) else "request"
        mc = kw(call, "max_concurrency")
        self.max_concurrency = mc.value if isinstance(mc, ast.Constant) else (ast.unparse(mc) if mc else None)
        self.alias = alias


class Module:
    def __init__(self, path, tree):
        self.path = path
        self.tree = tree
        self.functions = {}
        self.classes = set()
        self.aliases = {}
        self.routes = []      # (fn, label)
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.functions[node.name] = node
            elif isinstance(node, ast.ClassDef):
                self.classes.add(node.name)
            elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                calls = depends_calls(node.value)
                if calls:
                    self.aliases[node.targets[0].id] = calls[0]
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in node.decorator_list:
                    if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in ROUTE_METHODS:
                        path = d.args[0].value if d.args and isinstance(d.args[0], ast.Constant) else "?"
                        self.routes.append((node, f"{d.func.attr.upper()} {path}"))
                        self.functions.setdefault(node.name, node)
                        break


def param_deps(fn, aliases):
    """[(param_name, Dep)] for a function's parameters."""
    out = []
    args = fn.args.args + fn.args.kwonlyargs
    defaults = [None] * (len(fn.args.args) - len(fn.args.defaults)) + list(fn.args.defaults) + list(fn.args.kw_defaults)
    for a, default in zip(args, defaults):
        found = []
        ann = a.annotation
        if isinstance(ann, ast.Name) and ann.id in aliases:
            found.append(Dep(aliases[ann.id], alias=ann.id))
        else:
            found += [Dep(c) for c in depends_calls(ann)]
        found += [Dep(c) for c in depends_calls(default)]
        out += [(a.arg, d) for d in found]
    return out


def is_generator(fn):
    return any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in ast.walk(fn))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="Python files or directories")
    ap.add_argument("--json", action="store_true", help="print graph and findings as JSON")
    ap.add_argument("--no-graph", action="store_true", help="print findings only")
    args = ap.parse_args()

    modules = []
    try:
        for p in args.paths:
            path = Path(p)
            if not path.exists():
                raise FileNotFoundError(p)
            files = sorted(path.rglob("*.py")) if path.is_dir() else [path]
            for f in files:
                if ".venv" in f.parts or "__pycache__" in f.parts:
                    continue
                modules.append(Module(f, ast.parse(f.read_text(encoding="utf-8"), filename=str(f))))
    except FileNotFoundError as e:
        print(f"error: no such file or directory: {e}", file=sys.stderr)
        return 2
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"error: cannot parse: {e}", file=sys.stderr)
        return 2

    functions, aliases, classes, owner = {}, {}, set(), {}
    for m in modules:
        for name, fn in m.functions.items():
            functions.setdefault(name, fn)
            owner.setdefault(name, m.path)
        aliases.update(m.aliases)
        classes |= m.classes

    findings = []

    def add(code, sev, path, line, msg):
        findings.append({"code": code, "severity": sev, "file": Path(path).as_posix(), "line": line, "message": msg})

    edges = {name: param_deps(fn, aliases) for name, fn in functions.items()}
    dep_targets = {d.target for deps in edges.values() for _, d in deps if d.target}
    route_fns = {fn.name for m in modules for fn, _ in m.routes}
    relevant = dep_targets | route_fns

    # FDI001 lifespan -> non-lifespan
    lifespan = {d.target for deps in edges.values() for _, d in deps if d.scope == "lifespan"}
    for name in sorted(lifespan):
        for pname, d in edges.get(name, []):
            if d.scope != "lifespan":
                fn = functions[name]
                add("FDI001", "high", owner[name], fn.lineno,
                    f"lifespan dependency {name}() depends on {d.target}() (parameter '{pname}') without scope=\"lifespan\" (DependencyScopeError)")

    # FDI004 repeated max_concurrency call sites
    sites = {}
    for m in modules:
        for node in ast.walk(m.tree):
            if isinstance(node, ast.Call) and call_name(node) == "Depends" and kw(node, "max_concurrency") is not None:
                t = call_name(node.args[0]) if node.args else None
                sites.setdefault(t, []).append((m.path, node.lineno))
    for target, where in sorted(sites.items(), key=lambda kv: str(kv[0])):
        if len(where) > 1:
            path, line = where[1]
            add("FDI004", "medium", path, line,
                f"{target}() has max_concurrency in {len(where)} separate Depends() calls (lines "
                f"{', '.join(str(w[1]) for w in where)}): each has its own limit; share one Annotated alias")

    for m in modules:
        for node in ast.walk(m.tree):
            # FDI007 on_event
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in node.decorator_list:
                    if isinstance(d, ast.Call) and call_name(d) == "on_event":
                        add("FDI007", "medium", m.path, node.lineno,
                            f"@on_event on {node.name}() is deprecated; move setup/cleanup into a lifespan dependency")
            # FDI009 Depends(Class)
            if isinstance(node, ast.Call) and call_name(node) in ("Depends", "Security") and node.args \
                    and isinstance(node.args[0], ast.Name) and node.args[0].id in classes:
                add("FDI009", "low", m.path, node.lineno,
                    f"Depends({node.args[0].id}) builds the class from request parameters; use a factory function")

        for name, fn in m.functions.items():
            if name not in relevant:
                continue
            gen = is_generator(fn)
            # FDI002 swallowed exceptions in yield deps
            if gen:
                for t in ast.walk(fn):
                    if isinstance(t, ast.Try) and any(isinstance(n, ast.Yield) for s in t.body for n in ast.walk(s)):
                        for h in t.handlers:
                            broad = h.type is None or call_name(h.type) in ("Exception", "BaseException")
                            reraises = any(isinstance(n, ast.Raise) for s in h.body for n in ast.walk(s))
                            if broad and not reraises:
                                add("FDI002", "high", m.path, h.lineno,
                                    f"yield dependency {name}() swallows exceptions; add a bare `raise` after rollback/logging")
            # FDI003 blocking in async
            if isinstance(fn, ast.AsyncFunctionDef):
                for n in ast.walk(fn):
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, (ast.Name, ast.Attribute)):
                        pair = (call_name(n.func.value), n.func.attr)
                        if pair in BLOCKING:
                            add("FDI003", "high", m.path, n.lineno,
                                f"blocking {ast.unparse(n.func)}() inside async def {name}(); use an async client, "
                                f"`def`, or `await asyncify(...)`")
            # FDI006 app.state
            for n in ast.walk(fn):
                if isinstance(n, ast.Attribute) and n.attr == "state" and isinstance(n.value, (ast.Name, ast.Attribute)) \
                        and call_name(n.value) == "app":
                    add("FDI006", "medium", m.path, n.lineno,
                        f"{name}() reads {ast.unparse(n)}; inject the resource with Depends(..., scope=\"lifespan\")")
                    break
            # FDI008 Depends as default
            for default in list(fn.args.defaults) + [d for d in fn.args.kw_defaults if d is not None]:
                if isinstance(default, ast.Call) and call_name(default) in ("Depends", "Security"):
                    add("FDI008", "low", m.path, default.lineno,
                        f"{name}(): {call_name(default)}() as default; define an Annotated alias (XDep) and use it")
            # FDI005 background tasks with request-scoped values
            yield_params = {p for p, d in edges.get(name, []) if d.target in functions
                            and is_generator(functions[d.target]) and d.scope != "lifespan"}
            for n in ast.walk(fn):
                if isinstance(n, ast.Call) and call_name(n) == "add_task":
                    used = [a.id for a in list(n.args[1:]) + [k.value for k in n.keywords] if isinstance(a, ast.Name)]
                    for u in used:
                        if u in yield_params:
                            add("FDI005", "medium", m.path, n.lineno,
                                f"{name}() passes '{u}' (from a yield dependency) to a background task; "
                                f"its cleanup runs first - pass an ID and open a new one in the task")

    graph = []

    def walk(name, seen, depth):
        nodes = []
        for pname, d in edges.get(name, []):
            target = d.target or "?"
            flags = []
            if d.scope != "request":
                flags.append(d.scope)
            if d.max_concurrency is not None:
                flags.append(f"max_concurrency={d.max_concurrency}")
            fn = functions.get(target)
            if fn is not None:
                if is_generator(fn):
                    flags.append("yield")
                flags.append("async" if isinstance(fn, ast.AsyncFunctionDef) else "def")
            if d.alias:
                flags.append(f"via {d.alias}")
            child = {"param": pname, "dependency": target, "flags": flags, "children": []}
            if target in functions and target not in seen and depth < 12:
                child["children"] = walk(target, seen | {target}, depth + 1)
            nodes.append(child)
        return nodes

    for m in modules:
        for fn, label in m.routes:
            graph.append({"route": label, "function": fn.name, "file": m.path.as_posix(), "line": fn.lineno,
                          "dependencies": walk(fn.name, {fn.name}, 0)})

    findings.sort(key=lambda x: (x["file"], x["line"], x["code"]))
    counts = {s: sum(1 for f in findings if f["severity"] == s) for s in ("high", "medium", "low")}
    if args.json:
        print(json.dumps({"graph": graph, "findings": findings, "counts": counts}, indent=2))
    else:
        if not args.no_graph:
            print(f"Dependency graph: {len(graph)} route(s), {len(dep_targets)} dependency function(s)")

            def show(nodes, indent):
                for n in nodes:
                    flags = f" [{', '.join(n['flags'])}]" if n["flags"] else ""
                    print(f"{'  ' * indent}- {n['param']}: {n['dependency']}(){flags}")
                    show(n["children"], indent + 1)

            for r in graph:
                print(f"{r['route']}  {r['function']}()  ({r['file']}:{r['line']})")
                show(r["dependencies"], 1)
            print()
        for f in findings:
            print(f"{f['code']} [{f['severity']}] {f['file']}:{f['line']}: {f['message']}")
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
