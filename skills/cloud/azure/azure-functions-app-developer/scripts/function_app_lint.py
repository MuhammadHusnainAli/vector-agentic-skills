#!/usr/bin/env python3
"""Lint a Python Azure Functions project written in the v2 (decorator) programming model.

Parses function_app.py and blueprint modules with `ast`; nothing is imported or executed.

Checks:
  AFD001 high    connection string / SAS literal with a secret (AccountKey=, SharedAccessKey=, Password=, sig=)
  AFD002 high    Blueprint created but never passed to app.register_functions(...) (its functions never load)
  AFD003 high    duplicate function name, or the same route + HTTP method served by two functions
  AFD004 high    blocking call (time.sleep, requests.*, urllib.request.urlopen) inside an async function
  AFD005 medium  anonymous HTTP endpoint with no comment saying who authenticates callers
  AFD006 medium  timer trigger with run_on_startup=True
  AFD007 medium  v1 function.json folders next to a v2 function_app.py (only one model loads)
  AFD008 low     function body uses `global` (module state is per instance, not shared)
  AFD009 low     HTTP function without a return annotation

Usage:
    python function_app_lint.py path/to/project
    python function_app_lint.py function_app.py blueprints/ [--json]

Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable input or syntax error.
"""

import argparse
import ast
import json
import os
import re
import sys

SKIP_DIRS = {".venv", "venv", ".python_packages", "__pycache__", ".git", "node_modules", ".azurite"}
APP_CTORS = {"FunctionApp", "AsgiFunctionApp", "WsgiFunctionApp", "DFApp"}
BP_CTORS = {"Blueprint"}
SECRET_RE = re.compile(r"(AccountKey|SharedAccessKey|Password|Pwd)=(?!\{|\$)[^;\s\"']{6,}|[?&]sig=[A-Za-z0-9%+/=]{10,}", re.I)
AUTH_COMMENT_RE = re.compile(r"#.*\b(auth|easy ?auth|apim|api management|jwt|token|public|anonymous|front ?door|entra)", re.I)
BLOCKING = {("time", "sleep"), ("urllib.request", "urlopen"), ("request", "urlopen")}
REQUESTS_VERBS = {"get", "post", "put", "patch", "delete", "head", "request"}
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def ctor_name(call):
    f = call.func
    if isinstance(f, ast.Attribute):
        return f.attr
    if isinstance(f, ast.Name):
        return f.id
    return None


def kwarg(call, name):
    for k in call.keywords:
        if k.arg == name:
            return k.value
    return None


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def is_anonymous(node):
    return node is not None and (dotted(node) or "").endswith("ANONYMOUS") or \
        isinstance(node, ast.Constant) and str(node.value).lower() == "anonymous"


class Module:
    def __init__(self, path, tree, lines):
        self.path, self.tree, self.lines = path, tree, lines
        self.stem = os.path.splitext(os.path.basename(path))[0]
        self.apps = {}        # var -> (ctor, call)
        self.bps = {}         # var -> line
        self.imports = {}     # local name -> (module stem, original name or None for module import)
        self.registered = []  # (module stem, var)
        self.functions = []   # dicts


def has_auth_comment(mod, start, end):
    lo = max(0, start - 3)
    return any(AUTH_COMMENT_RE.search(mod.lines[i]) for i in range(lo, min(end, len(mod.lines))))


def analyse(mod, add):
    for node in ast.walk(mod.tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and SECRET_RE.search(node.value):
            add("AFD001", "high", mod.path, node.lineno, "secret in a connection string / URL literal; use identity-based "
                                                          "connections (<NAME>__fullyQualifiedNamespace) or Key Vault")
        if isinstance(node, ast.ImportFrom) and node.module:
            for a in node.names:
                mod.imports[a.asname or a.name] = (node.module.split(".")[-1], a.name)
        elif isinstance(node, ast.Import):
            for a in node.names:
                mod.imports[a.asname or a.name.split(".")[0]] = (a.name.split(".")[-1], None)

    for node in mod.tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name):
            name, ctor = node.targets[0].id, ctor_name(node.value)
            if ctor in APP_CTORS:
                mod.apps[name] = (ctor, node.value)
                level = kwarg(node.value, "http_auth_level")
                if ctor in ("AsgiFunctionApp", "WsgiFunctionApp") and (level is None or is_anonymous(level)) \
                        and not has_auth_comment(mod, node.lineno - 1, node.end_lineno):
                    add("AFD005", "medium", mod.path, node.lineno,
                        f"{ctor} serves every route anonymously; add a comment naming who authenticates callers "
                        "(Easy Auth, APIM, JWT in the app) or use FUNCTION level")
            elif ctor in BP_CTORS:
                mod.bps[name] = node.lineno

    for node in ast.walk(mod.tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "register_functions" \
                and node.args:
            arg = node.args[0]
            if isinstance(arg, ast.Name):
                if arg.id in mod.bps:
                    mod.registered.append((mod.stem, arg.id))
                elif arg.id in mod.imports:
                    stem, orig = mod.imports[arg.id]
                    mod.registered.append((stem, orig or arg.id))
            elif isinstance(arg, ast.Attribute) and isinstance(arg.value, ast.Name):
                stem = mod.imports.get(arg.value.id, (arg.value.id, None))[0]
                mod.registered.append((stem, arg.attr))

    owners = set(mod.apps) | set(mod.bps)
    app_anon = any(is_anonymous(kwarg(c, "http_auth_level")) for k, c in mod.apps.values() if k in ("FunctionApp", "DFApp"))
    for node in ast.walk(mod.tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        decs = [d for d in node.decorator_list if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                and isinstance(d.func.value, ast.Name) and d.func.value.id in owners]
        attrs = [d.func.attr for d in decs]
        if not any(a.endswith("_trigger") or a in ("route", "schedule") for a in attrs):
            continue
        fname = node.name
        route = methods = None
        for d in decs:
            if d.func.attr == "function_name":
                v = kwarg(d, "name") or (d.args[0] if d.args else None)
                if isinstance(v, ast.Constant):
                    fname = v.value
            if d.func.attr == "route":
                r = kwarg(d, "route") or (d.args[0] if d.args else None)
                route = r.value if isinstance(r, ast.Constant) else fname
                m = kwarg(d, "methods")
                if isinstance(m, (ast.List, ast.Tuple)):
                    methods = {str(getattr(e, "value", "")).upper() for e in m.elts}
                level = kwarg(d, "auth_level")
                anon = is_anonymous(level) or (level is None and app_anon)
                start = min(x.lineno for x in node.decorator_list)
                if anon and not has_auth_comment(mod, start - 1, node.lineno):
                    add("AFD005", "medium", mod.path, node.lineno, f"function '{fname}' is anonymous with no comment "
                                                                   "explaining who authenticates callers")
                if node.returns is None:
                    add("AFD009", "low", mod.path, node.lineno, f"HTTP function '{fname}' has no return annotation "
                                                                "(-> func.HttpResponse)")
            if d.func.attr in ("timer_trigger", "schedule"):
                v = kwarg(d, "run_on_startup")
                if isinstance(v, ast.Constant) and v.value is True:
                    add("AFD006", "medium", mod.path, node.lineno, f"timer '{fname}' has run_on_startup=True; it fires on "
                                                                   "every restart and scale-out")
        mod.functions.append({"name": fname, "route": route, "methods": methods, "line": node.lineno})

        for sub in ast.walk(node):
            if isinstance(sub, ast.Global):
                add("AFD008", "low", mod.path, sub.lineno, f"function '{fname}' writes module-level state; it is per "
                                                           "instance and lost on scale-in")
                break
        if isinstance(node, ast.AsyncFunctionDef):
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call):
                    name = dotted(sub.func) or ""
                    head, _, tail = name.rpartition(".")
                    if (head, tail) in BLOCKING or (head == "requests" and tail in REQUESTS_VERBS):
                        add("AFD004", "high", mod.path, sub.lineno, f"blocking call {name}() inside async function "
                                                                    f"'{fname}' stalls the event loop; use an async "
                                                                    "client / asyncio.sleep or a plain def")


def collect(paths):
    py, fjson = [], []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, names in os.walk(p):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
                for n in sorted(names):
                    full = os.path.join(root, n).replace(os.sep, "/")
                    if n.endswith(".py"):
                        py.append(full)
                    elif n == "function.json":
                        fjson.append(full)
        else:
            py.append(p)
    return py, fjson


def main():
    ap = argparse.ArgumentParser(description="Lint a Python v2 Azure Functions project.")
    ap.add_argument("paths", nargs="+", help="function_app.py, blueprint files or project directories")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args()

    findings = []

    def add(code, sev, path, line, msg):
        findings.append({"code": code, "severity": sev, "path": path, "line": line, "message": msg})

    py, fjson = collect(args.paths)
    if not py:
        print("error: no Python files found", file=sys.stderr)
        return 2
    mods = []
    for f in py:
        try:
            with open(f, encoding="utf-8") as fh:
                text = fh.read()
            mods.append(Module(f, ast.parse(text, filename=f), text.splitlines()))
        except (OSError, SyntaxError, UnicodeDecodeError) as e:
            print(f"error: {f}: {e}", file=sys.stderr)
            return 2
    for m in mods:
        analyse(m, add)

    has_app = any(m.apps for m in mods)
    registered = {r for m in mods for r in m.registered}
    if has_app:
        for m in mods:
            for var, line in m.bps.items():
                if (m.stem, var) not in registered:
                    add("AFD002", "high", m.path, line, f"Blueprint '{var}' is never registered with "
                                                        "app.register_functions(); its functions won't load")
        if fjson:
            add("AFD007", "medium", fjson[0], 1, f"{len(fjson)} v1 function.json file(s) next to a v2 function_app.py; "
                                                 "migrate them to decorators (only one model loads)")

    funcs = [(m.path, f) for m in mods for f in m.functions]
    seen = {}
    for path, f in funcs:
        if f["name"] in seen:
            add("AFD003", "high", path, f["line"], f"duplicate function name '{f['name']}' (also {seen[f['name']]})")
        else:
            seen[f["name"]] = f"{path}:{f['line']}"
    routes = {}
    for path, f in funcs:
        if f["route"] is None:
            continue
        key = f["route"].strip("/").lower()
        for other_path, other in routes.get(key, []):
            a, b = f["methods"], other["methods"]
            if a is None or b is None or a & b:
                add("AFD003", "high", path, f["line"], f"route '{f['route']}' already served by '{other['name']}' "
                                                       f"({other_path}:{other['line']}) for the same method")
                break
        routes.setdefault(key, []).append((path, f))

    findings.sort(key=lambda x: (x["path"], x["line"], SEVERITY_ORDER[x["severity"]], x["code"]))
    counts = {s: sum(1 for x in findings if x["severity"] == s) for s in SEVERITY_ORDER}
    if args.json:
        print(json.dumps({"functions": len(funcs), "findings": findings, "counts": counts}, indent=2))
    else:
        for x in findings:
            print(f"{x['code']} [{x['severity']}] {x['path']}:{x['line']}: {x['message']}")
        print(f"{len(funcs)} function(s) checked; {len(findings)} finding(s): "
              f"{counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
