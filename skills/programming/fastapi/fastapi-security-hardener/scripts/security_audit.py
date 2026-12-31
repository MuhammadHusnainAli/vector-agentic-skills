#!/usr/bin/env python3
"""Audit FastAPI code for security mistakes that reach production.

Static AST checks over .py files (directories are walked; tests, venvs and migrations are skipped).

Checks:
  FSH001 high    jwt.decode() without algorithms=, or with signature/expiry verification switched off
  FSH002 medium  python-jose imported (unmaintained; use PyJWT and catch jwt.InvalidTokenError)
  FSH003 high    CORSMiddleware with allow_origins=["*"] (or allow_origin_regex=".*") and allow_credentials=True
  FSH004 high    hardcoded secret: a SECRET/KEY/TOKEN/PASSWORD name assigned a string literal of 8+ characters
  FSH005 medium  weak password hashing: passlib CryptContext with md5/sha1/des schemes, or hashlib md5/sha1/sha256 on a password
  FSH006 high    token, API key or signature compared with == or != (timing leak; use secrets.compare_digest / hmac.compare_digest)
  FSH007 high    SQL built with an f-string, % or + passed to execute()/text()/exec() (SQL injection)
  FSH008 medium  TLS verification disabled: verify=False on an HTTP client call or client constructor
  FSH009 medium  exception text returned to clients: HTTPException(detail=str(exc)) or f-string containing the exception
  FSH010 medium  FastAPI() without max_body_size (unbounded request bodies; FastAPI 0.164+)
  FSH011 low     FastAPI() keeps /docs, /redoc and /openapi.json on by default (decide per environment)
  FSH012 medium  OAuth2PasswordBearer/APIKeyHeader declared but no Security()/Depends() uses it in the same file
  FSH013 medium  app.mcp() without auth= (FastAPI dependencies do not protect MCP tools)

Usage:
    python security_audit.py src/app [more paths ...] [--json] [--min-severity low|medium|high]

Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable input or syntax error.
"""

import argparse
import ast
import json
import os
import re
import sys

SEV_ORDER = {"low": 0, "medium": 1, "high": 2}
SKIP_DIRS = {".venv", "venv", "node_modules", "__pycache__", ".git", "migrations", "alembic", "site-packages"}
SECRET_NAME = re.compile(r"(secret|api_?key|token|password|passwd|private_?key|signing_?key)", re.I)
SAFE_SECRET_VALUE = re.compile(r"^(changeme|change-me|your[-_].*|<.*>|\$\{.*\}|xxx+|test.*|dummy.*|example.*)$", re.I)
COMPARE_NAME = re.compile(r"(token|api_?key|secret|signature|digest|hmac|password)", re.I)
WEAK_SCHEMES = {"md5_crypt", "sha1_crypt", "des_crypt", "plaintext", "ldap_md5", "ldap_sha1", "hex_md5", "hex_sha1"}


def name_of(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def kw(call, key):
    for k in call.keywords:
        if k.arg == key:
            return k.value
    return None


def is_true(node):
    return isinstance(node, ast.Constant) and node.value is True


def is_false(node):
    return isinstance(node, ast.Constant) and node.value is False


def mentions_exception(node, exc_names):
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and sub.id in exc_names:
            return True
    return False


def dynamic_string(node):
    if isinstance(node, ast.JoinedStr):
        return any(isinstance(v, ast.FormattedValue) for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mod, ast.Add)):
        return any(isinstance(s, (ast.Constant, ast.JoinedStr)) and
                   (isinstance(getattr(s, "value", None), str) or isinstance(s, ast.JoinedStr))
                   for s in (node.left, node.right))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return isinstance(node.func.value, ast.Constant) and isinstance(node.func.value.value, str)
    return False


class Auditor(ast.NodeVisitor):
    def __init__(self, path, source):
        self.path = path
        self.source = source
        self.findings = []
        self.exc_names = set()
        self.security_schemes = {}  # var name -> line
        self.used_names = set()

    def add(self, code, sev, node, msg):
        self.findings.append({"code": code, "severity": sev, "path": self.path,
                              "line": getattr(node, "lineno", 0), "message": msg})

    # ---- imports
    def visit_ImportFrom(self, node):
        if node.module and node.module.split(".")[0] == "jose":
            self.add("FSH002", "medium", node, "python-jose is unmaintained; use PyJWT (import jwt) and catch jwt.InvalidTokenError")
        self.generic_visit(node)

    def visit_Import(self, node):
        for a in node.names:
            if a.name.split(".")[0] == "jose":
                self.add("FSH002", "medium", node, "python-jose is unmaintained; use PyJWT (import jwt) and catch jwt.InvalidTokenError")
        self.generic_visit(node)

    # ---- exceptions in scope
    def visit_ExceptHandler(self, node):
        if node.name:
            self.exc_names.add(node.name)
        self.generic_visit(node)

    # ---- assignments: secrets, security schemes
    def visit_Assign(self, node):
        value = node.value
        for target in node.targets:
            tname = name_of(target)
            if not tname:
                continue
            if (SECRET_NAME.search(tname) and isinstance(value, ast.Constant) and isinstance(value.value, str)
                    and len(value.value) >= 8 and not SAFE_SECRET_VALUE.match(value.value)
                    and not tname.lower().endswith(("_url", "_header", "_name", "_field", "_env", "_scheme", "_type"))):
                self.add("FSH004", "high", node, f"hardcoded secret in '{tname}'; load it from settings/env or Key Vault")
            if isinstance(value, ast.Call) and name_of(value.func) in ("OAuth2PasswordBearer", "APIKeyHeader",
                                                                       "APIKeyQuery", "APIKeyCookie", "HTTPBearer",
                                                                       "OAuth2AuthorizationCodeBearer"):
                self.security_schemes[tname] = node.lineno
        self.generic_visit(node)

    def visit_AnnAssign(self, node):
        tname = name_of(node.target)
        v = node.value
        if (tname and v is not None and SECRET_NAME.search(tname) and isinstance(v, ast.Constant)
                and isinstance(v.value, str) and len(v.value) >= 8 and not SAFE_SECRET_VALUE.match(v.value)
                and not tname.lower().endswith(("_url", "_header", "_name", "_field", "_env", "_scheme", "_type"))):
            self.add("FSH004", "high", node, f"hardcoded default for secret field '{tname}'; require it from the environment")
        self.generic_visit(node)

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load):
            self.used_names.add(node.id)

    # ---- comparisons
    def visit_Compare(self, node):
        if any(isinstance(op, (ast.Eq, ast.NotEq)) for op in node.ops):
            sides = [node.left, *node.comparators]
            named = [s for s in sides if COMPARE_NAME.search(name_of(s) or dotted(s) or "")]
            consts_none = any(isinstance(s, ast.Constant) and s.value in (None, "") for s in sides)
            if named and not consts_none and len(sides) == 2:
                self.add("FSH006", "high", node,
                         f"'{name_of(named[0]) or dotted(named[0])}' compared with ==; use secrets.compare_digest()")
        self.generic_visit(node)

    # ---- calls
    def visit_Call(self, node):
        fname = name_of(node.func)
        full = dotted(node.func)

        if full.endswith("jwt.decode") or (fname == "decode" and full.startswith("jwt")):
            if kw(node, "algorithms") is None:
                self.add("FSH001", "high", node, "jwt.decode() without algorithms=[...] (algorithm confusion)")
            opts = kw(node, "options")
            if isinstance(opts, ast.Dict):
                for k, v in zip(opts.keys, opts.values):
                    if isinstance(k, ast.Constant) and k.value in ("verify_signature", "verify_exp", "verify_aud") and is_false(v):
                        self.add("FSH001", "high", node, f"jwt.decode() with {k.value}=False")

        if fname == "add_middleware" and node.args and name_of(node.args[0]) == "CORSMiddleware":
            origins = kw(node, "allow_origins")
            regex = kw(node, "allow_origin_regex")
            star = (isinstance(origins, (ast.List, ast.Tuple)) and any(
                isinstance(e, ast.Constant) and e.value == "*" for e in origins.elts)) or (
                isinstance(regex, ast.Constant) and regex.value in (".*", "^.*$", ".+"))
            if star and is_true(kw(node, "allow_credentials")):
                self.add("FSH003", "high", node, "CORS allows any origin with credentials; list exact origins")

        if fname == "CryptContext":
            schemes = kw(node, "schemes")
            if isinstance(schemes, (ast.List, ast.Tuple)):
                weak = [e.value for e in schemes.elts if isinstance(e, ast.Constant) and e.value in WEAK_SCHEMES]
                if weak:
                    self.add("FSH005", "medium", node, f"weak password schemes {weak}; use pwdlib[argon2] PasswordHash.recommended()")
        if full in ("hashlib.md5", "hashlib.sha1", "hashlib.sha256", "hashlib.sha512") and node.args:
            if re.search(r"pass(word|wd)?", ast.unparse(node.args[0]), re.I):
                self.add("FSH005", "medium", node, f"{full}() on a password; use Argon2 via pwdlib")

        if fname in ("execute", "text", "exec", "executemany", "exec_driver_sql") and node.args:
            if dynamic_string(node.args[0]):
                self.add("FSH007", "high", node, f"SQL built dynamically and passed to {fname}(); use bound parameters")

        if is_false(kw(node, "verify")):
            self.add("FSH008", "medium", node, f"TLS verification disabled in {full or fname}(verify=False)")

        if fname == "HTTPException":
            detail = kw(node, "detail") or (node.args[1] if len(node.args) > 1 else None)
            if detail is not None and self.exc_names and mentions_exception(detail, self.exc_names):
                self.add("FSH009", "medium", node, "exception text sent to the client in HTTPException.detail; log it, return a generic message")

        if fname == "FastAPI" and isinstance(node.func, ast.Name):
            if kw(node, "max_body_size") is None:
                self.add("FSH010", "medium", node, "FastAPI() without max_body_size; set an app-wide limit (e.g. 1 MiB) and raise it per upload route")
            if kw(node, "docs_url") is None and kw(node, "openapi_url") is None:
                self.add("FSH011", "low", node, "docs and openapi.json are public by default; set openapi_url=None in production if the API is private")

        if fname == "mcp" and isinstance(node.func, ast.Attribute) and kw(node, "auth") is None:
            self.add("FSH013", "medium", node, "app.mcp() without auth=; FastAPI dependencies don't apply to MCP tools")

        self.generic_visit(node)

    def finish(self):
        for var, line in self.security_schemes.items():
            if var not in self.used_names:
                self.findings.append({"code": "FSH012", "severity": "medium", "path": self.path, "line": line,
                                      "message": f"security scheme '{var}' is never used by a dependency in this file"})


def iter_files(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
                for f in sorted(files):
                    if f.endswith(".py") and not f.startswith("test_") and not f.endswith("_test.py"):
                        yield os.path.join(root, f)
        else:
            yield p


def audit(path):
    with open(path, encoding="utf-8") as fh:
        source = fh.read()
    tree = ast.parse(source, filename=path)
    a = Auditor(path, source)
    a.visit(tree)
    a.finish()
    return a.findings


def main():
    ap = argparse.ArgumentParser(description="Audit FastAPI code for security mistakes (FSH001-FSH013).")
    ap.add_argument("paths", nargs="+", help="Python files or directories")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    ap.add_argument("--min-severity", choices=list(SEV_ORDER), default="low", help="hide findings below this severity")
    args = ap.parse_args()

    findings = []
    for path in iter_files(args.paths):
        try:
            findings += audit(path)
        except FileNotFoundError:
            print(f"error: {path}: no such file or directory", file=sys.stderr)
            return 2
        except (SyntaxError, UnicodeDecodeError) as e:
            print(f"error: {path}: cannot parse: {e}", file=sys.stderr)
            return 2

    findings = [f for f in findings if SEV_ORDER[f["severity"]] >= SEV_ORDER[args.min_severity]]
    findings.sort(key=lambda f: (f["path"], f["line"], f["code"]))
    counts = {s: sum(f["severity"] == s for f in findings) for s in ("high", "medium", "low")}
    if args.json:
        print(json.dumps({"findings": findings, "counts": counts}, indent=2))
    else:
        for f in findings:
            print(f"{f['code']} [{f['severity']}] {f['path']}:{f['line']}: {f['message']}")
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
