#!/usr/bin/env python3
"""Find SQL that can leak data across tenants: queries on tenant tables without a tenant predicate, and tenant tables
without PostgreSQL row-level security.

Scans .sql files (statements split on ';'), and SQL string literals in .py (AST: plain strings and f-strings) and
.ts/.tsx/.js/.mjs files (quoted and template strings). A string counts as SQL when it starts with SELECT, WITH,
INSERT, UPDATE, DELETE or CREATE, or contains SELECT ... FROM.

Checks:
  MTA001 high    SELECT/UPDATE/DELETE on a tenant table with no tenant predicate (tenant_id = ..., IN, = ANY,
                 current_setting('app.tenant_id')). Reported as low when the scanned DDL enables RLS on the table.
  MTA002 high    UPDATE or DELETE on a tenant table with no WHERE clause at all
  MTA003 medium  INSERT into a tenant table whose column list omits the tenant column
  MTA004 high    tenant value interpolated into SQL text (f-string {..}, ${..}, + concatenation): injection and
                 cross-tenant risk; bind it as a parameter
  MTA005 medium  CREATE TABLE for a tenant table without ALTER TABLE ... ENABLE ROW LEVEL SECURITY in the scanned SQL
  MTA006 medium  RLS enabled but no CREATE POLICY ... ON the table (RLS with no policy denies everything to non-owners
                 and is usually a half-finished migration)
  MTA007 low     RLS enabled without FORCE ROW LEVEL SECURITY: the table owner (often the app role) bypasses policies
  MTA008 high    CREATE TABLE for a tenant table without the tenant column
  MTA009 low     UNIQUE constraint on a tenant table that does not include the tenant column (values collide across
                 tenants, and the error reveals that another tenant uses the value)

Usage:
    python tenant_query_audit.py src/ migrations/ --tenant-tables orders,invoices,customers
    python tenant_query_audit.py app/ --config tenant_tables.txt --tenant-column org_id --json

The config file lists tenant tables, one per line or comma-separated ('#' starts a comment).

Exit codes: 0 no high/medium findings, 1 findings, 2 bad input (missing path, no tenant tables, unreadable file).
"""

import argparse
import ast
import json
import os
import re
import sys

EXTS = {".sql", ".py", ".ts", ".tsx", ".js", ".mjs"}
SQL_START = re.compile(r"^\s*(select|with|insert|update|delete|create)\b", re.I)
SELECT_FROM = re.compile(r"\bselect\b[\s\S]*\bfrom\b", re.I)
TABLE_REF = re.compile(r"\b(from|join|update|into)\s+((?:\"?\w+\"?\.)?\"?\w+\"?)", re.I)
CREATE_TABLE = re.compile(r"\bcreate\s+table\s+(?:if\s+not\s+exists\s+)?((?:\"?\w+\"?\.)?\"?\w+\"?)\s*\(", re.I)
ENABLE_RLS = re.compile(r"\balter\s+table\s+(?:only\s+)?((?:\"?\w+\"?\.)?\"?\w+\"?)\s+enable\s+row\s+level\s+security", re.I)
FORCE_RLS = re.compile(r"\balter\s+table\s+(?:only\s+)?((?:\"?\w+\"?\.)?\"?\w+\"?)\s+force\s+row\s+level\s+security", re.I)
POLICY = re.compile(r"\bcreate\s+policy\s+\"?\w+\"?\s+on\s+((?:\"?\w+\"?\.)?\"?\w+\"?)", re.I)
TS_STRING = re.compile(r"`(?:\\.|[^`\\])*`|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"", re.S)


def norm(name):
    return name.replace('"', "").split(".")[-1].lower()


def strip_comments(sql):
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return re.sub(r"--[^\n]*", " ", sql)


def looks_like_sql(text):
    return bool(SQL_START.match(text) or SELECT_FROM.search(text))


def extract(path, text):
    """Yield (line, sql, interpolated_names) tuples. interpolated_names: list of interpolated expressions as text."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".sql":
        line, pos = 1, 0
        for chunk in text.split(";"):
            start_line = line + chunk[: len(chunk) - len(chunk.lstrip())].count("\n")
            line += chunk.count("\n")
            pos += len(chunk) + 1
            if chunk.strip():
                yield start_line, chunk, []
        return
    if ext == ".py":
        tree = ast.parse(text, filename=path)
        parents = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                parents[child] = node
        for node in ast.walk(tree):
            if isinstance(node, ast.JoinedStr):
                parts, names = [], []
                for v in node.values:
                    if isinstance(v, ast.Constant):
                        parts.append(str(v.value))
                    else:
                        expr = ast.unparse(v.value)
                        names.append(expr)
                        parts.append("{" + expr + "}")
                sql = "".join(parts)
                if looks_like_sql(sql):
                    yield node.lineno, sql, names
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if isinstance(parents.get(node), ast.JoinedStr):
                    continue
                parent = parents.get(node)
                names = []
                if isinstance(parent, ast.BinOp) and isinstance(parent.op, ast.Add):
                    other = parent.right if parent.left is node else parent.left
                    names.append(ast.unparse(other))
                if looks_like_sql(node.value):
                    yield node.lineno, node.value, names
        return
    for m in TS_STRING.finditer(text):
        raw = m.group(0)
        body = raw[1:-1]
        names = re.findall(r"\$\{([^}]*)\}", body) if raw[0] == "`" else []
        tail = text[m.end(): m.end() + 40]
        cm = re.match(r"\s*\+\s*([\w.]+)", tail)
        if cm:
            names.append(cm.group(1))
        if looks_like_sql(body):
            yield text.count("\n", 0, m.start()) + 1, body, names


def has_tenant_predicate(sql, col):
    c = re.escape(col)
    return bool(re.search(rf"\b(?:\w+\.)?\"?{c}\"?\s*(=|in\b|is\s+not\s+distinct)", sql, re.I)
                or re.search(r"current_setting\s*\(\s*'app\.\w*tenant", sql, re.I))


def table_body(sql, start):
    depth, i = 0, start
    while i < len(sql):
        if sql[i] == "(":
            depth += 1
        elif sql[i] == ")":
            depth -= 1
            if depth == 0:
                return sql[start + 1: i]
        i += 1
    return sql[start + 1:]


def audit(paths, tables, col):
    stmts, findings = [], []
    for root in paths:
        files = [root] if os.path.isfile(root) else [
            os.path.join(d, f).replace(os.sep, "/") for d, _, fs in os.walk(root) for f in sorted(fs)
            if os.path.splitext(f)[1].lower() in EXTS and "node_modules" not in d]
        for path in sorted(files):
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            try:
                for line, sql, names in extract(path, text):
                    stmts.append((path, line, strip_comments(sql), names))
            except SyntaxError as e:
                raise ValueError(f"{path}: syntax error: {e.msg} (line {e.lineno})") from None

    rls = {norm(m.group(1)) for _, _, s, _ in stmts for m in ENABLE_RLS.finditer(s)}
    forced = {norm(m.group(1)) for _, _, s, _ in stmts for m in FORCE_RLS.finditer(s)}
    policies = {norm(m.group(1)) for _, _, s, _ in stmts for m in POLICY.finditer(s)}

    def add(code, sev, path, line, msg):
        findings.append({"code": code, "severity": sev, "file": path, "line": line, "message": msg})

    for path, line, sql, names in stmts:
        ct = CREATE_TABLE.search(sql)
        if ct and norm(ct.group(1)) in tables:
            t = norm(ct.group(1))
            body = table_body(sql, ct.end() - 1)
            if not re.search(rf"^\s*\"?{re.escape(col)}\"?\s+\w", body, re.I | re.M):
                add("MTA008", "high", path, line, f"CREATE TABLE {t} has no {col} column")
            if t not in rls:
                add("MTA005", "medium", path, line, f"tenant table {t} has no ENABLE ROW LEVEL SECURITY in the scanned SQL")
            else:
                if t not in policies:
                    add("MTA006", "medium", path, line, f"RLS enabled on {t} but no CREATE POLICY ... ON {t}")
                if t not in forced:
                    add("MTA007", "low", path, line, f"RLS on {t} without FORCE ROW LEVEL SECURITY: the owner role bypasses it")
            for um in re.finditer(r"\bunique\s*\(([^)]*)\)", body, re.I):
                if col not in [c.strip().strip('"').lower() for c in um.group(1).split(",")]:
                    add("MTA009", "low", path, line, f"UNIQUE ({um.group(1).strip()}) on {t} does not include {col}")
            for cm in re.finditer(r"^\s*\"?(\w+)\"?\s+[^,\n]*\bunique\b", body, re.I | re.M):
                if cm.group(1).lower() not in (col, "constraint") and not cm.group(0).lower().lstrip().startswith("unique"):
                    add("MTA009", "low", path, line, f"column {cm.group(1)} is UNIQUE on {t} without {col}")
            continue
        if re.match(r"^\s*(create|alter|drop)\b", sql, re.I):
            continue
        refs = {norm(m.group(2)) for m in TABLE_REF.finditer(sql)} & tables
        if not refs:
            continue
        verb = (re.match(r"^\s*(\w+)", sql) or re.match("", "")).group(0).strip().lower()
        hit = ", ".join(sorted(refs))
        tenantish = [n for n in names if re.search(r"tenant|org|account|workspace", n, re.I)]
        if tenantish or re.search(rf"\b{re.escape(col)}\s*=\s*['\"]?(\{{|\$\{{)", sql, re.I):
            add("MTA004", "high", path, line, f"tenant value interpolated into SQL text ({', '.join(tenantish) or col}); "
                                              "pass it as a bound parameter")
        if verb == "insert":
            cols = re.search(r"\binto\s+[\w.\"]+\s*\(([^)]*)\)", sql, re.I)
            if cols and col not in [c.strip().strip('"').lower() for c in cols.group(1).split(",")]:
                add("MTA003", "medium", path, line, f"INSERT into {hit} without {col} in the column list")
            continue
        if verb in ("update", "delete") and not re.search(r"\bwhere\b", sql, re.I):
            add("MTA002", "high", path, line, f"{verb.upper()} on {hit} with no WHERE clause")
            continue
        if not has_tenant_predicate(sql, col):
            if refs <= rls:
                add("MTA001", "low", path, line, f"query on {hit} has no {col} predicate; relies on row-level security")
            else:
                add("MTA001", "high", path, line, f"query on {hit} has no {col} predicate")
    return findings


def load_tables(args):
    names = []
    if args.tenant_tables:
        names += args.tenant_tables.split(",")
    if args.config:
        with open(args.config, encoding="utf-8") as fh:
            for raw in fh:
                names += raw.split("#", 1)[0].replace(",", " ").split()
    return {n.strip().lower() for n in names if n.strip()}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("paths", nargs="+", help="files or directories (.sql, .py, .ts, .tsx, .js, .mjs)")
    ap.add_argument("--tenant-tables", help="comma-separated tenant-scoped table names")
    ap.add_argument("--config", help="file listing tenant tables (one per line or comma-separated)")
    ap.add_argument("--tenant-column", default="tenant_id", help="tenant column name (default tenant_id)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        tables = load_tables(args)
        if not tables:
            print("error: give --tenant-tables or --config with at least one table", file=sys.stderr)
            return 2
        for p in args.paths:
            if not os.path.exists(p):
                print(f"error: {p}: no such file or directory", file=sys.stderr)
                return 2
        findings = audit(args.paths, tables, args.tenant_column.lower())
    except (OSError, UnicodeDecodeError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    findings.sort(key=lambda f: (f["file"], f["line"], f["code"]))
    sev = [f["severity"] for f in findings]
    if args.json:
        print(json.dumps({"findings": findings}, indent=2))
    else:
        for f in findings:
            print(f"{f['code']} [{f['severity']}] {f['file']}:{f['line']}: {f['message']}")
        print(f"{len(findings)} finding(s): {sev.count('high')} high, {sev.count('medium')} medium, {sev.count('low')} low")
    return 1 if any(s in ("high", "medium") for s in sev) else 0


if __name__ == "__main__":
    sys.exit(main())
