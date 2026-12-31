#!/usr/bin/env python3
"""Find legacy patterns in a FastAPI codebase and print the modern rewrite for each (FastAPI 0.170+, Pydantic 2).

Python files are analysed with the AST; Dockerfiles, shell scripts, Procfiles, YAML and pyproject.toml are scanned
as text for start commands, base images and Python version bounds.

Checks (Python):
  FCE001 medium  FastAPI marker as default (q: str = Query(...), user = Depends(...)) -> Annotated[...]
  FCE002 medium  regex= -> pattern=
  FCE003 high    unknown keyword on Query/Path/Header/Cookie/Body/Form/File (raises TypeError since 0.155) -> json_schema_extra
  FCE004 high    pydantic.v1 imports / BaseSettings from pydantic (removed) -> Pydantic 2 / pydantic-settings
  FCE005 medium  Pydantic 1 API: class Config/orm_mode, .dict(), .json(), .parse_obj(), .from_orm(), @validator, @root_validator
  FCE006 medium  @app.on_event("startup"/"shutdown") -> lifespan dependencies
  FCE007 low     app.state used for shared resources -> Depends(..., scope="lifespan")
  FCE008 medium  python-jose -> PyJWT (import jwt; catch jwt.InvalidTokenError)
  FCE009 medium  passlib CryptContext -> pwdlib[argon2] PasswordHash.recommended() (keep a verifier for old hashes)
  FCE010 low     httpx -> httpx2 (FastAPI docs default; keep httpx where a third-party SDK needs it)
  FCE011 medium  ORJSONResponse / UJSONResponse (deprecated) -> return the typed value
  FCE012 low     JSONResponse(content=jsonable_encoder(...)) -> return the value with a return type / response_model
  FCE013 medium  hand-framed SSE or JSON Lines via StreamingResponse -> EventSourceResponse / yield typed items
  FCE014 high    FastAPI(openapi_prefix=...) (removed) ; medium: FastAPI(root_path=...) (deprecated) -> fastapi run --root-path
  FCE015 low     StaticFiles(html=True) SPA mount or index.html catch-all -> app.frontend("/", directory="dist")
  FCE016 low     FastAPIInstrumentor / logfire.instrument_fastapi -> native OpenTelemetry (FastAPI(telemetry=...))
  FCE017 medium  iterating app.routes / router.routes (now a tree since 0.137) -> fastapi.routing.iter_route_contexts()
  FCE018 high    blocking call (time.sleep, requests.*, urlopen) inside async def
Checks (text files):
  FCE019 medium  `uvicorn module:app` start command -> `fastapi run` with [tool.fastapi] entrypoint
  FCE020 medium  Python < 3.11 (requires-python, python:3.x base image) or tiangolo/uvicorn-gunicorn-fastapi image
  FCE021 low     pyproject depends on FastAPI but has no [tool.fastapi] entrypoint, or uses fastapi-slim

Usage:
    python fastapi_modernize.py .                 # whole project
    python fastapi_modernize.py src/app Dockerfile pyproject.toml --json

Exit codes: 0 no high/medium findings, 1 high/medium findings, 2 unreadable input or syntax error.
"""

import argparse
import ast
import json
import re
import sys
from pathlib import Path

MARKERS = {"Query", "Path", "Header", "Cookie", "Body", "Form", "File", "Depends", "Security"}
PARAM_MARKERS = {"Query", "Path", "Header", "Cookie", "Body", "Form", "File"}
KNOWN_KW = {"alias", "alias_priority", "allow_inf_nan", "convert_underscores", "decimal_places", "default",
            "default_factory", "deprecated", "description", "discriminator", "embed", "example", "examples",
            "fail_fast", "ge", "gt", "include_in_schema", "json_schema_extra", "le", "lt", "max_digits", "max_length",
            "media_type", "min_length", "multiple_of", "openapi_examples", "pattern", "regex", "serialization_alias",
            "strict", "title", "union_mode", "validate_default", "validation_alias"}
BLOCKING = {("time", "sleep"), ("requests", "get"), ("requests", "post"), ("requests", "put"), ("requests", "patch"),
            ("requests", "delete"), ("requests", "request"), ("request", "urlopen"), ("urllib", "urlopen")}
PYDANTIC_V1_METHODS = {"parse_obj": "Model.model_validate(data)", "from_orm": "Model.model_validate(obj)",
                       "parse_raw": "Model.model_validate_json(text)", "construct": "Model.model_construct(...)",
                       "update_forward_refs": "Model.model_rebuild()"}
TEXT_NAMES = re.compile(r"^(Dockerfile.*|Containerfile|Procfile|.*\.(sh|ya?ml|toml|cfg|ini|service|txt))$", re.I)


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


def annotated_rewrite(arg, call):
    """Suggested Annotated form for `arg: T = Marker(default, **kw)`."""
    marker = call_name(call)
    t = ast.unparse(arg.annotation) if arg.annotation is not None else "Any"
    args = list(call.args)
    default = None
    if marker not in ("Depends", "Security") and args:
        first = args.pop(0)
        if not (isinstance(first, ast.Constant) and first.value is Ellipsis):
            default = ast.unparse(first)
    keywords, extra = [], []
    for k in call.keywords:
        if k.arg == "default":
            default = ast.unparse(k.value)
        elif k.arg == "regex":
            keywords.append(f"pattern={ast.unparse(k.value)}")
        elif marker in PARAM_MARKERS and k.arg and k.arg not in KNOWN_KW:
            extra.append(f"{k.arg!r}: {ast.unparse(k.value)}")
        else:
            keywords.append(ast.unparse(k))
    if extra:
        keywords.append(f"json_schema_extra={{{', '.join(extra)}}}")
    if default == "None" and "None" not in t and "Optional" not in t:
        t = f"{t} | None"
    inner = ", ".join([ast.unparse(a) for a in args] + keywords)
    out = f"{arg.arg}: Annotated[{t}, {marker}({inner})]"
    return out + (f" = {default}" if default is not None else "")


class Finder(ast.NodeVisitor):
    def __init__(self, path, findings):
        self.path = path
        self.findings = findings
        self.async_depth = []

    def add(self, code, sev, node, msg, fix):
        self.findings.append({"code": code, "severity": sev, "file": self.path.as_posix(),
                              "line": getattr(node, "lineno", 0), "message": msg, "suggestion": fix})

    # imports ---------------------------------------------------------------
    def visit_Import(self, node):
        for a in node.names:
            if a.name.startswith("pydantic.v1"):
                self.add("FCE004", "high", node, f"import {a.name}", "migrate the models to Pydantic 2 (FastAPI no longer supports pydantic.v1)")
            if a.name == "jose" or a.name.startswith("jose."):
                self.add("FCE008", "medium", node, f"import {a.name}", "import jwt  # PyJWT; catch jwt.InvalidTokenError")
            if a.name == "httpx":
                self.add("FCE010", "low", node, "import httpx", "import httpx2 (update exceptions, transports and MockTransport together)")
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        mod = node.module or ""
        names = {a.name for a in node.names}
        if mod.startswith("pydantic.v1"):
            self.add("FCE004", "high", node, f"from {mod} import ...", "migrate the models to Pydantic 2 (FastAPI no longer supports pydantic.v1)")
        if mod == "pydantic" and "BaseSettings" in names:
            self.add("FCE004", "high", node, "from pydantic import BaseSettings",
                     "from pydantic_settings import BaseSettings, SettingsConfigDict  (uv add pydantic-settings)")
        if mod.startswith("jose"):
            self.add("FCE008", "medium", node, f"from {mod} import ...", "import jwt  # PyJWT; jwt.decode(token, key, algorithms=[...]); catch jwt.InvalidTokenError")
        if mod.startswith("passlib"):
            self.add("FCE009", "medium", node, f"from {mod} import ...",
                     "from pwdlib import PasswordHash; password_hash = PasswordHash.recommended()  (verify old hashes, rehash on login)")
        if mod == "httpx":
            self.add("FCE010", "low", node, "from httpx import ...", "from httpx2 import ...")
        if mod == "fastapi.responses" and names & {"ORJSONResponse", "UJSONResponse"}:
            self.add("FCE011", "medium", node, f"imports {', '.join(sorted(names & {'ORJSONResponse', 'UJSONResponse'}))}",
                     "return the value with a return annotation; Pydantic serializes JSON in Rust")
        if mod.startswith("opentelemetry.instrumentation.fastapi"):
            self.add("FCE016", "low", node, "opentelemetry-instrumentation-fastapi",
                     "use FastAPI's native OpenTelemetry; port exclusions to FastAPI(telemetry={'exclude': ...})")
        self.generic_visit(node)

    # functions -------------------------------------------------------------
    def visit_FunctionDef(self, node):
        for d in node.decorator_list:
            if isinstance(d, ast.Call) and call_name(d) == "on_event":
                self.add("FCE006", "medium", d, f"@on_event on {node.name}()",
                         "put setup before `yield` and cleanup after it in a dependency with Depends(fn, scope=\"lifespan\")")
            if call_name(d) in ("validator", "root_validator"):
                new = "field_validator" if call_name(d) == "validator" else "model_validator(mode=...)"
                self.add("FCE005", "medium", d, f"@{call_name(d)} on {node.name}()", f"@{new} (Pydantic 2)")
        args = node.args.args + node.args.kwonlyargs
        defaults = [None] * (len(node.args.args) - len(node.args.defaults)) + list(node.args.defaults) + list(node.args.kw_defaults)
        for a, default in zip(args, defaults):
            if isinstance(default, ast.Call) and call_name(default) in MARKERS:
                self.add("FCE001", "medium", default, f"{node.name}(): parameter '{a.arg}' = {call_name(default)}(...)",
                         annotated_rewrite(a, default))
        self.async_depth.append(isinstance(node, ast.AsyncFunctionDef))
        self.generic_visit(node)
        self.async_depth.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        for item in node.body:
            if isinstance(item, ast.ClassDef) and item.name == "Config":
                fields = [t.targets[0].id for t in item.body if isinstance(t, ast.Assign) and isinstance(t.targets[0], ast.Name)]
                fix = "model_config = ConfigDict(" + ", ".join(
                    "from_attributes=True" if f == "orm_mode" else f"{f}=..." for f in fields) + ")"
                if any(call_name(b) == "BaseSettings" for b in node.bases):
                    fix = "model_config = SettingsConfigDict(" + ", ".join(f"{f}=..." for f in fields) + ")"
                self.add("FCE005", "medium", item, f"class {node.name}: nested class Config", fix)
        self.generic_visit(node)

    def visit_For(self, node):
        it = node.iter
        if isinstance(it, ast.Attribute) and it.attr == "routes":
            self.add("FCE017", "medium", node, f"for ... in {ast.unparse(it)}",
                     f"for ctx in iter_route_contexts({ast.unparse(it)}): ctx.path, ctx.route  (or app.openapi()['paths'])")
        self.generic_visit(node)

    def visit_Assign(self, node):
        for t in node.targets:
            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Attribute) and t.value.attr == "state" \
                    and call_name(t.value.value) == "app":
                self.add("FCE007", "low", node, f"{ast.unparse(t)} = ...",
                         f"{t.attr.title().replace('_', '')}Dep = Annotated[..., Depends(get_{t.attr}, scope=\"lifespan\")]")
        self.generic_visit(node)

    def visit_Call(self, node):
        name = call_name(node)
        if name in PARAM_MARKERS | {"Field"} and kw(node, "regex") is not None:
            self.add("FCE002", "medium", node, f"{name}(regex=...)", f"{name}(pattern=...)")
        if name in PARAM_MARKERS:
            unknown = [k.arg for k in node.keywords if k.arg and k.arg not in KNOWN_KW]
            if unknown:
                extra = ", ".join(f"'{u}': {ast.unparse(kw(node, u))}" for u in unknown)
                self.add("FCE003", "high", node, f"{name}() unknown keyword(s): {', '.join(unknown)}",
                         f"{name}(json_schema_extra={{{extra}}})")
        for k in node.keywords:
            if k.arg in ("default_response_class", "response_class") and call_name(k.value) in ("ORJSONResponse", "UJSONResponse"):
                self.add("FCE011", "medium", node, f"{k.arg}={call_name(k.value)}", "remove it; declare return types instead")
        if name == "JSONResponse":
            content = kw(node, "content") or (node.args[0] if node.args else None)
            if isinstance(content, ast.Call) and call_name(content) == "jsonable_encoder":
                self.add("FCE012", "low", node, "JSONResponse(jsonable_encoder(...))",
                         "return the object and declare the return type (status/headers via Response parameter)")
        if name == "StreamingResponse":
            media = kw(node, "media_type")
            mt = media.value if isinstance(media, ast.Constant) else ""
            if mt == "text/event-stream":
                self.add("FCE013", "medium", node, "StreamingResponse(media_type='text/event-stream')",
                         "@app.get(..., response_class=EventSourceResponse) and yield items / ServerSentEvent(...)")
            elif mt in ("application/x-ndjson", "application/jsonl", "application/json-lines"):
                self.add("FCE013", "medium", node, f"StreamingResponse(media_type='{mt}')",
                         "declare -> AsyncIterable[Item] and yield items (FastAPI streams JSON Lines)")
        if name == "FastAPI":
            if kw(node, "openapi_prefix") is not None:
                self.add("FCE014", "high", node, "FastAPI(openapi_prefix=...) was removed", "fastapi run --root-path /prefix")
            if kw(node, "root_path") is not None:
                self.add("FCE014", "medium", node, "FastAPI(root_path=...) is deprecated", "fastapi run --root-path /prefix")
        if name == "mount" and node.args:
            target = node.args[1] if len(node.args) > 1 else kw(node, "app")
            if isinstance(target, ast.Call) and call_name(target) == "StaticFiles":
                html = kw(target, "html")
                if isinstance(html, ast.Constant) and html.value is True:
                    self.add("FCE015", "low", node, "StaticFiles(html=True) mount for a frontend",
                             'app.frontend("/", directory="dist")  # API routes keep priority; SPA fallback built in')
        if name == "FileResponse" and node.args and isinstance(node.args[0], ast.Constant) \
                and str(node.args[0].value).endswith("index.html"):
            self.add("FCE015", "low", node, "catch-all returning index.html",
                     'app.frontend("/", directory="dist", fallback="index.html")')
        if name in ("instrument_app", "instrument_fastapi"):
            self.add("FCE016", "low", node, f"{ast.unparse(node.func)}()",
                     "remove; FastAPI emits traces/metrics/logs natively (FASTAPI_OTEL_AUTO_CONFIGURE=true for exporters)")
        if isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            if attr in PYDANTIC_V1_METHODS and isinstance(node.func.value, ast.Name) and node.func.value.id[:1].isupper():
                self.add("FCE005", "medium", node, f"{ast.unparse(node.func)}()", PYDANTIC_V1_METHODS[attr])
            if attr in ("dict", "json") and not node.args and isinstance(node.func.value, (ast.Name, ast.Attribute)) \
                    and all(k.arg in ("exclude_unset", "exclude_none", "exclude", "include", "by_alias", "exclude_defaults")
                            for k in node.keywords) and (node.keywords or attr == "dict"):
                new = "model_dump" if attr == "dict" else "model_dump_json"
                self.add("FCE005", "medium", node, f"{ast.unparse(node.func)}()",
                         f"{ast.unparse(node.func.value)}.{new}({', '.join(ast.unparse(k) for k in node.keywords)})")
            if self.async_depth and self.async_depth[-1] and isinstance(node.func.value, (ast.Name, ast.Attribute)) \
                    and (call_name(node.func.value), attr) in BLOCKING:
                self.add("FCE018", "high", node, f"blocking {ast.unparse(node.func)}() in async def",
                         "use an async client (httpx2.AsyncClient, asyncio.sleep), make the function `def`, or await asyncify(...)")
        if isinstance(node.func, ast.Name) and node.func.id == "CryptContext":
            self.add("FCE009", "medium", node, "CryptContext(...)", "PasswordHash.recommended() from pwdlib[argon2]")
        self.generic_visit(node)


def scan_text(path, findings):
    text = path.read_text(encoding="utf-8", errors="replace")

    def add(code, sev, line, msg, fix):
        findings.append({"code": code, "severity": sev, "file": path.as_posix(), "line": line, "message": msg, "suggestion": fix})

    for i, line in enumerate(text.splitlines(), 1):
        m = re.search(r"\buvicorn\s+([\w.]+:\w+)", line) or re.search(r'"uvicorn",\s*"([\w.]+:\w+)"', line)
        if m and not line.lstrip().startswith("#"):
            add("FCE019", "medium", i, f"start command uses uvicorn {m.group(1)}",
                f'[tool.fastapi] entrypoint = "{m.group(1)}" and `fastapi run` (dev: `fastapi dev`)')
        m = re.match(r"\s*FROM\s+(\S+)", line, re.I)
        if m:
            image = m.group(1)
            if "uvicorn-gunicorn-fastapi" in image or "tiangolo/" in image:
                add("FCE020", "medium", i, f"legacy base image {image}",
                    'FROM python:3.13-slim, install deps with uv, CMD ["fastapi", "run"]')
            v = re.search(r"python:(\d+)\.(\d+)", image)
            if v and (int(v.group(1)), int(v.group(2))) < (3, 11):
                add("FCE020", "medium", i, f"base image {image}: FastAPI needs Python 3.11+ (since 0.162.6)", "FROM python:3.13-slim")
    if path.name == "pyproject.toml":
        m = re.search(r'requires-python\s*=\s*"[^"]*?>=\s*3\.(\d+)', text)
        if m and int(m.group(1)) < 11:
            line = text[:m.start()].count("\n") + 1
            add("FCE020", "medium", line, f"requires-python allows 3.{m.group(1)}", 'requires-python = ">=3.11"')
        if re.search(r'"fastapi(\[|[<>=~!]|")', text) or "fastapi-slim" in text:
            if "[tool.fastapi]" not in text:
                add("FCE021", "low", 1, "no [tool.fastapi] entrypoint", 'add [tool.fastapi] with entrypoint = "app.main:app"')
            if "fastapi-slim" in text:
                line = text[:text.index("fastapi-slim")].count("\n") + 1
                add("FCE021", "low", line, "fastapi-slim dependency", '"fastapi[standard]"')


def iter_files(paths):
    for p in paths:
        path = Path(p)
        if not path.exists():
            raise FileNotFoundError(p)
        if path.is_file():
            yield path
            continue
        for f in sorted(path.rglob("*")):
            if f.is_file() and not ({".venv", "node_modules", "__pycache__", ".git"} & set(f.parts)):
                if f.suffix == ".py" or TEXT_NAMES.match(f.name):
                    yield f


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="files or directories (Python, Dockerfile, pyproject.toml, shell, YAML)")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    args = ap.parse_args()

    findings = []
    try:
        for f in iter_files(args.paths):
            if f.suffix == ".py":
                Finder(f, findings).visit(ast.parse(f.read_text(encoding="utf-8"), filename=str(f)))
            else:
                scan_text(f, findings)
    except FileNotFoundError as e:
        print(f"error: no such file or directory: {e}", file=sys.stderr)
        return 2
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"error: cannot parse: {e}", file=sys.stderr)
        return 2

    findings.sort(key=lambda x: (x["file"], x["line"], x["code"]))
    counts = {s: sum(1 for x in findings if x["severity"] == s) for s in ("high", "medium", "low")}
    if args.json:
        print(json.dumps({"findings": findings, "counts": counts}, indent=2))
    else:
        for x in findings:
            print(f"{x['code']} [{x['severity']}] {x['file']}:{x['line']}: {x['message']}")
            print(f"    -> {x['suggestion']}")
        print(f"\n{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
