#!/usr/bin/env python3
"""Line-based security and hygiene linter for Bicep files.

Complements `az bicep lint` (which knows resource schemas) with checks for the mistakes that leak secrets, weaken TLS
or break repeat deployments. Standard library only.

Checks:
  BIC001 high    secret-looking parameter (password, secret, key, token, connection string) without @secure()
  BIC002 high    output exposes a secret: listKeys(/listCredentials(/listConnectionStrings(, primaryKey,
                 AccountKey=, or a @secure() parameter (unless the output itself is @secure())
  BIC003 medium  hardcoded location string on a resource (use a location parameter)
  BIC004 high    supportsHttpsTrafficOnly/httpsOnly false, or TLS 1.0/1.1 minimums
  BIC005 high    allowBlobPublicAccess: true
  BIC006 low     publicNetworkAccess: 'Enabled' (confirm it is intended)
  BIC007 low     API version older than two years relative to --today (latest-stable exceptions skipped)
  BIC008 high    role assignment name not built with guid(...)
  BIC009 medium  hardcoded subscription ID or tenant ID GUID
  BIC010 medium  connection string with AccountKey= built in the template (prefer managed identity)
  BIC011 low     parameter without @description

Usage:
    python bicep_lint.py main.bicep [more.bicep or directories ...] [--today 2026-12-31] [--json]

Exit codes: 0 no high/medium findings, 1 high/medium findings, 2 unreadable input or bad arguments.
"""

import argparse
import datetime as dt
import json
import os
import re
import sys

SECRET_PARAM = re.compile(r"(password|passwd|pwd|secret|token|apikey|api_key|accesskey|accountkey|connectionstring|connstr|privatekey|credential|sas)", re.I)
NOT_SECRET_PARAM = re.compile(r"(name|id|uri|url|endpoint|enabled|expiry|expiration|length|type|public|vault|version|count|policy|rotation)$", re.I)
GUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
RESOURCE = re.compile(r"^\s*resource\s+\w+\s+'([^'@]+)@(\d{4}-\d{2}-\d{2})(-preview)?'")
# Versions that are old but still the newest stable API for the type (Dec 2026).
LATEST_STABLE = {
    "microsoft.authorization/roleassignments": "2022-04-01",
    "microsoft.insights/components": "2020-02-02",
}
OUTPUT_SECRET = re.compile(r"(listKeys\(|listCredentials\(|listConnectionStrings\(|listAccountSas\(|listServiceSas\(|\.primaryKey|\.secondaryKey|primaryMasterKey|AccountKey=|SharedAccessKey=)", re.I)


def strip_comments(lines):
    """Remove // and /* */ comments outside single-quoted strings; keep line numbering."""
    out, in_block = [], False
    for line in lines:
        res, i, in_str = [], 0, False
        while i < len(line):
            if in_block:
                if line.startswith("*/", i):
                    in_block, i = False, i + 2
                else:
                    i += 1
                continue
            ch = line[i]
            if ch == "'" and not in_str:
                in_str = True
            elif ch == "'" and in_str:
                in_str = not (i + 1 < len(line) and line[i + 1] == "'")
            elif not in_str and line.startswith("//", i):
                break
            elif not in_str and line.startswith("/*", i):
                in_block, i = True, i + 2
                continue
            res.append(ch)
            i += 1
        out.append("".join(res).rstrip())
    return out


def balance(text):
    return sum(text.count(c) for c in "([{") - sum(text.count(c) for c in ")]}")


def lint_text(text, path, today):
    findings = []

    def add(code, sev, line, msg):
        findings.append({"code": code, "severity": sev, "file": path, "line": line, "message": msg})

    lines = strip_comments(text.splitlines())
    decorators, secure_params = [], set()
    params = []  # (name, line, decorators)
    i = 0
    role_assignment_pending = None
    while i < len(lines):
        line, ln = lines[i], i + 1
        s = line.strip()
        if not s:
            i += 1
            continue
        if s.startswith("@"):
            name = re.match(r"@(?:sys\.)?(\w+)", s)
            decorators.append(name.group(1).lower() if name else "")
            depth = balance(s)
            while depth > 0 and i + 1 < len(lines):  # multi-line decorator such as @allowed([ ... ])
                i += 1
                depth += balance(lines[i])
            i += 1
            continue
        m = re.match(r"^param\s+(\w+)\s+([\w.]+)", s)
        if m:
            params.append((m.group(1), ln, list(decorators), m.group(2)))
            if "secure" in decorators:
                secure_params.add(m.group(1))
        mo = re.match(r"^output\s+(\w+)\s+\S+\s*=\s*(.*)$", s)
        if mo:
            expr, j, depth = mo.group(2), i, balance(mo.group(2))
            while depth > 0 and j + 1 < len(lines):
                j += 1
                expr += " " + lines[j].strip()
                depth += balance(lines[j])
            if "secure" not in decorators:
                hit = OUTPUT_SECRET.search(expr)
                secretish = secure_params | {n for n, *_ in params if SECRET_PARAM.search(n) and not NOT_SECRET_PARAM.search(n)}
                leaked = sorted(p for p in secretish if re.search(rf"\b{p}\b", expr))
                if hit or leaked:
                    what = hit.group(1) if hit else f"secret parameter {leaked[0]}"
                    add("BIC002", "high", ln, f"output {mo.group(1)} exposes a secret via {what}; outputs are stored in "
                        "deployment history and readable with Reader access")
        decorators = []

        rm = RESOURCE.match(line)
        if rm:
            rtype, version = rm.group(1), rm.group(2)
            if rtype.lower() == "microsoft.authorization/roleassignments":
                role_assignment_pending = ln
            latest = LATEST_STABLE.get(rtype.lower())
            age = (today - dt.date.fromisoformat(version)).days
            if age > 730 and latest != version:
                add("BIC007", "low", ln, f"{rtype}@{version}{rm.group(3) or ''} is {age // 365} years old; "
                    "check for a newer stable API version")
        if role_assignment_pending and re.match(r"^\s*name:", line):
            if "guid(" not in line:
                add("BIC008", "high", ln, "role assignment name is not built with guid(...); use "
                    "guid(scope.id, principalId, roleDefinitionId) so redeployments are idempotent")
            role_assignment_pending = None

        if re.match(r"^\s*location:\s*'(?!global')[^']+'", line):
            add("BIC003", "medium", ln, "hardcoded location; use a parameter defaulting to resourceGroup().location")
        if re.search(r"\b(supportsHttpsTrafficOnly|httpsOnly)\s*:\s*false\b", line):
            add("BIC004", "high", ln, f"{re.search(r'(supportsHttpsTrafficOnly|httpsOnly)', line).group(1)} is false; "
                "require HTTPS")
        tls = re.search(r"\b(minimumTlsVersion|minTlsVersion|minimalTlsVersion)\s*:\s*'(TLS1_0|TLS1_1|1\.0|1\.1)'", line)
        if tls:
            add("BIC004", "high", ln, f"{tls.group(1)} is {tls.group(2)}; use TLS1_2 / '1.2' or higher")
        if re.search(r"\ballowBlobPublicAccess\s*:\s*true\b", line):
            add("BIC005", "high", ln, "allowBlobPublicAccess is true: containers can be made anonymously readable")
        if re.search(r"\bpublicNetworkAccess\s*:\s*'Enabled'", line):
            add("BIC006", "low", ln, "publicNetworkAccess is 'Enabled'; confirm, or use private endpoints and 'Disabled'")
        if re.search(rf"/subscriptions/{GUID}", line) or re.search(rf"\b(subscriptionId|tenantId)\s*:\s*'{GUID}'", line) or \
                re.search(rf"^param\s+(subscriptionId|tenantId)\s+string\s*=\s*'{GUID}'", s):
            add("BIC009", "medium", ln, "hardcoded subscription/tenant ID; use subscription().subscriptionId, "
                "tenant().tenantId or a parameter")
        if "AccountKey=" in line and not mo:
            add("BIC010", "medium", ln, "connection string with AccountKey built in the template; use identity-based "
                "settings (e.g. AzureWebJobsStorage__accountName) or a Key Vault reference")
        i += 1

    for name, ln, decs, ptype in params:
        if SECRET_PARAM.search(name) and not NOT_SECRET_PARAM.search(name) and "secure" not in decs \
                and ptype in ("string", "object"):
            add("BIC001", "high", ln, f"parameter {name} looks like a secret but has no @secure(); its value is "
                "stored in plain text in deployment history")
        if "description" not in decs:
            add("BIC011", "low", ln, f"parameter {name} has no @description")
    return findings


def collect(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                files += [os.path.join(root, n) for n in sorted(names) if n.endswith(".bicep")]
        else:
            files.append(p)
    return files


def main():
    ap = argparse.ArgumentParser(description="Security and hygiene linter for Bicep files.")
    ap.add_argument("paths", nargs="+", help=".bicep files or directories")
    ap.add_argument("--today", default="2026-12-31", help="reference date for API version age (YYYY-MM-DD)")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    args = ap.parse_args()
    try:
        today = dt.date.fromisoformat(args.today)
    except ValueError:
        print(f"error: --today must be YYYY-MM-DD, got {args.today!r}", file=sys.stderr)
        return 2

    findings = []
    files = collect(args.paths)
    if not files:
        print("error: no .bicep files found", file=sys.stderr)
        return 2
    for f in files:
        try:
            with open(f, encoding="utf-8-sig") as fh:
                text = fh.read()
        except OSError as e:
            print(f"error: cannot read {f}: {e.strerror}", file=sys.stderr)
            return 2
        findings += lint_text(text, f.replace(os.sep, "/") if os.sep != "/" else f, today)

    findings.sort(key=lambda x: (x["file"], x["line"], x["code"]))
    counts = {s: sum(x["severity"] == s for x in findings) for s in ("high", "medium", "low")}
    if args.json:
        print(json.dumps({"findings": findings, "summary": counts}, indent=2))
    else:
        for x in findings:
            print(f"{x['code']} [{x['severity']}] {x['file']}:{x['line']}: {x['message']}")
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low "
              f"in {len(files)} file(s)")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
