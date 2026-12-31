#!/usr/bin/env python3
"""Audit FastAPI path operations for API design problems (static AST analysis, no imports).

Finds routes declared with @<app_or_router>.get/post/put/patch/delete/head/options/api_route(...) and checks
their signatures, decorators and routers.

Checks:
  FAD001 medium  no return annotation and no response_model: the response is not validated, filtered or documented
  FAD002 medium  one function serves several HTTP methods (api_route methods=[...] or stacked decorators)
  FAD003 medium  verb in the path ('/createUser', '/get-orders'): let the HTTP method carry the action
  FAD004 medium  request body typed as dict/Any: no validation, no schema, accepts anything
  FAD005 medium  GET/HEAD/DELETE with a Pydantic model parameter not marked Query(): it becomes a request body
  FAD006 medium  GET returns list[...] with no pagination parameter (limit/offset/cursor/page or a Query() model)
  FAD007 medium  FastAPI marker as the parameter default (q: str = Query(...), db = Depends(...)): use Annotated
  FAD008 medium  regex= in Query/Path/Header/Cookie/Field: renamed to pattern=
  FAD009 low     create-style POST (create_/add_/register_... or POST to a collection) without status_code=201
  FAD010 low     APIRouter(...) without tags=: operations land in "default" in docs and generated SDKs
  FAD011 low     path parameter not snake_case ({userId}): inconsistent with Python names and other routes
  FAD012 low     no operation_id and no generate_unique_id_function: SDK method names like read_item_items__id__get

Usage:
    python route_audit.py src/app            # files or directories (recursive *.py)
    python route_audit.py main.py --json
    python route_audit.py src --min-severity medium

Exit codes: 0 no high/medium findings, 1 high/medium findings, 2 unreadable input or syntax error.
"""

import argparse
import ast
import json
import re
import sys
from pathlib import Path

METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}
MARKERS = {"Query", "Path", "Header", "Cookie", "Body", "Form", "File", "Depends", "Security"}
VERBS = ("get", "create", "update", "delete", "remove", "add", "fetch", "list", "make", "set", "do", "post", "put",
         "edit", "modify", "insert", "retrieve", "save")
CREATE_PREFIXES = ("create", "add", "register", "insert", "new", "upload", "submit")
PAGINATION_NAMES = {"limit", "offset", "cursor", "page", "page_size", "per_page", "size", "after", "before", "skip",
                    "take", "pagination", "page_params"}
SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2}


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


def const_str(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def ann_text(node):
    return ast.unparse(node) if node is not None else ""


def unwrap_annotated(ann):
    """Return (base annotation, [metadata calls]) for Annotated[...] or plain annotations."""
    if isinstance(ann, ast.Subscript) and call_name(ann.value) == "Annotated":
        elts = ann.slice.elts if isinstance(ann.slice, ast.Tuple) else [ann.slice]
        return elts[0], [e for e in elts[1:] if isinstance(e, ast.Call)]
    return ann, []


class Collector(ast.NodeVisitor):
    def __init__(self):
        self.models = set()        # BaseModel/SQLModel subclasses
        self.aliases = {}          # Name = Annotated[...]
        self.routers = {}          # var -> (prefix, has_tags, lineno)
        self.unique_id_fn = False
        self.routes = []

    def visit_ClassDef(self, node):
        bases = {call_name(b) for b in node.bases}
        if bases & {"BaseModel", "SQLModel", "RootModel"} or bases & self.models:
            self.models.add(node.name)
        self.generic_visit(node)

    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if isinstance(node.value, ast.Subscript) and call_name(node.value.value) == "Annotated":
                self.aliases[name] = node.value
            if isinstance(node.value, ast.Call):
                fn = call_name(node.value)
                if fn == "APIRouter":
                    prefix = const_str(kw(node.value, "prefix")) or ""
                    self.routers[name] = (prefix, kw(node.value, "tags") is not None, node.lineno)
                if fn in ("FastAPI", "APIRouter") and kw(node.value, "generate_unique_id_function") is not None:
                    self.unique_id_fn = True
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        decos = []
        for d in node.decorator_list:
            if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and isinstance(d.func.value, ast.Name):
                attr = d.func.attr
                if attr in METHODS or attr == "api_route":
                    path = const_str(d.args[0]) if d.args else const_str(kw(d, "path"))
                    if attr == "api_route":
                        m = kw(d, "methods")
                        methods = [const_str(e).lower() for e in getattr(m, "elts", []) if const_str(e)] or ["get"]
                    else:
                        methods = [attr]
                    decos.append({"owner": d.func.value.id, "path": path or "", "methods": methods, "call": d})
        if decos:
            self.routes.append((node, decos))
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef


def audit_file(path, col, findings, report_unique_id):
    def add(code, sev, line, msg):
        findings.append({"code": code, "severity": sev, "file": path.as_posix(), "line": line, "message": msg})

    for name, (prefix, has_tags, line) in col.routers.items():
        if not has_tags:
            add("FAD010", "low", line, f"APIRouter {name} has no tags=")

    for fn, decos in col.routes:
        methods = sorted({m for d in decos for m in d["methods"]})
        first = decos[0]
        prefix = col.routers.get(first["owner"], ("", True, 0))[0]
        full = (prefix + first["path"]) or "/"
        label = f"{'/'.join(m.upper() for m in methods)} {full}"
        line = fn.lineno

        has_model = any(kw(d["call"], "response_model") is not None for d in decos)
        has_class = any(kw(d["call"], "response_class") is not None for d in decos)
        if fn.returns is None and not has_model and not has_class:
            add("FAD001", "medium", line, f"{label}: no return annotation or response_model on {fn.name}()")

        if len(methods) > 1:
            add("FAD002", "medium", line, f"{label}: {fn.name}() handles {len(methods)} methods; use one function per operation")

        for seg in [s for s in full.split("/") if s and not s.startswith("{")]:
            low = seg.lower()
            for verb in VERBS:
                if re.match(rf"{verb}(?:[A-Z_\-]|$)", seg) or (low.startswith(verb + "-") or low.startswith(verb + "_")):
                    if low not in ("settings", "listings", "updates", "posts"):
                        add("FAD003", "medium", line, f"{label}: verb '{verb}' in segment '{seg}'")
                    break

        for p in re.findall(r"{([^}:]+)(?::[^}]*)?}", full):
            if not re.fullmatch(r"[a-z][a-z0-9_]*", p):
                add("FAD011", "low", line, f"{label}: path parameter '{p}' is not snake_case")

        args = fn.args.args + fn.args.kwonlyargs
        defaults = [None] * (len(fn.args.args) - len(fn.args.defaults)) + list(fn.args.defaults) + list(fn.args.kw_defaults)
        params = {a.arg for a in args}
        pagination = bool(params & PAGINATION_NAMES)
        for a, default in zip(args, defaults):
            ann = a.annotation
            if isinstance(ann, ast.Name) and ann.id in col.aliases:
                ann = col.aliases[ann.id]
            base, meta = unwrap_annotated(ann)
            meta_names = {call_name(m) for m in meta}
            if isinstance(default, ast.Call) and call_name(default) in MARKERS:
                add("FAD007", "medium", line,
                    f"{label}: parameter '{a.arg}' uses {call_name(default)}() as default; "
                    f"use {a.arg}: Annotated[{ann_text(a.annotation) or '...'}, {call_name(default)}(...)]")
                meta_names.add(call_name(default))
            for m in meta + ([default] if isinstance(default, ast.Call) else []):
                if call_name(m) in MARKERS | {"Field"} and kw(m, "regex") is not None:
                    add("FAD008", "medium", line, f"{label}: parameter '{a.arg}' uses regex=; rename to pattern=")
            base_txt = ann_text(base)
            is_model = call_name(base) in col.models or base_txt.split("|")[0].strip() in col.models
            if is_model and "Query" in meta_names:
                pagination = True
            body_like = not meta_names & {"Query", "Path", "Header", "Cookie", "Depends", "Security", "Form", "File"}
            if (set(methods) & {"post", "put", "patch"} and body_like and a.arg not in ("self", "request", "response")
                    and re.fullmatch(r"(dict|Dict|Any|typing\.Any|dict\[.*\]|Dict\[.*\])", base_txt)):
                add("FAD004", "medium", line, f"{label}: body parameter '{a.arg}: {base_txt}'; declare a Pydantic model")
            if set(methods) & {"get", "head", "delete"} and is_model and body_like:
                add("FAD005", "medium", line,
                    f"{label}: parameter '{a.arg}: {base_txt}' becomes a request body; use Annotated[{base_txt}, Query()]")

        ret = ann_text(fn.returns)
        if "get" in methods and re.match(r"(list|List|Sequence|collections\.abc\.Sequence)\[", ret) and not pagination \
                and not re.search(r"[{]", full.rsplit("/", 1)[-1]):
            add("FAD006", "medium", line, f"{label}: returns {ret} without pagination parameters")

        if methods == ["post"]:
            status = [kw(d["call"], "status_code") for d in decos if kw(d["call"], "status_code") is not None]
            creates = fn.name.startswith(CREATE_PREFIXES) or not re.search(r"{[^}]+}$|:[a-z]+$", full)
            if creates and not status and fn.name.split("_")[0] not in ("search", "login", "token", "verify", "query"):
                add("FAD009", "low", line, f"{label}: create-style POST without status_code=201")

        if report_unique_id and not any(kw(d["call"], "operation_id") is not None for d in decos):
            add("FAD012", "low", line, f"{label}: no operation_id (and no generate_unique_id_function)")


def iter_files(paths):
    for p in paths:
        path = Path(p)
        if path.is_dir():
            yield from sorted(x for x in path.rglob("*.py") if ".venv" not in x.parts and "__pycache__" not in x.parts)
        elif path.exists():
            yield path
        else:
            raise FileNotFoundError(p)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="Python files or directories")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    ap.add_argument("--min-severity", choices=["low", "medium", "high"], default="low")
    args = ap.parse_args()

    parsed = []
    try:
        for f in iter_files(args.paths):
            col = Collector()
            col.visit(ast.parse(f.read_text(encoding="utf-8"), filename=str(f)))
            parsed.append((f, col))
    except FileNotFoundError as e:
        print(f"error: no such file or directory: {e}", file=sys.stderr)
        return 2
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"error: cannot parse: {e}", file=sys.stderr)
        return 2

    unique_id = any(c.unique_id_fn for _, c in parsed)
    # share model/alias knowledge across files (schemas usually live in another module)
    models = set().union(*(c.models for _, c in parsed)) if parsed else set()
    aliases = {k: v for _, c in parsed for k, v in c.aliases.items()}
    findings = []
    routes = 0
    for f, col in parsed:
        col.models |= models
        col.aliases = {**aliases, **col.aliases}
        routes += len(col.routes)
        audit_file(f, col, findings, report_unique_id=not unique_id)

    floor = SEVERITY_ORDER[args.min_severity]
    findings = [x for x in findings if SEVERITY_ORDER[x["severity"]] >= floor]
    findings.sort(key=lambda x: (x["file"], x["line"], x["code"]))
    counts = {s: sum(1 for x in findings if x["severity"] == s) for s in ("high", "medium", "low")}
    if args.json:
        print(json.dumps({"routes": routes, "findings": findings, "counts": counts}, indent=2))
    else:
        for x in findings:
            print(f"{x['code']} [{x['severity']}] {x['file']}:{x['line']}: {x['message']}")
        print(f"\n{routes} route(s) checked; {len(findings)} finding(s): "
              f"{counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
