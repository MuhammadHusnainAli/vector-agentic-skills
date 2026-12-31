#!/usr/bin/env python3
"""Lint bash and PowerShell scripts that call the Azure CLI.

Checks (only files that contain at least one `az` command are reported on):
  AZC001 high    secret on the command line: literal --password/--client-secret/-p value, AccountKey= or
                 SharedAccessKey= in a connection string, SAS signature (sig=) in a URL
  AZC002 high    `az login` with a username and password (ROPC; fails once MFA is enforced)
  AZC003 medium  no strict mode: bash without `set -e`/`set -o errexit`, PowerShell without
                 `$ErrorActionPreference = 'Stop'`
  AZC004 medium  mutating az command but the script never runs `az account set` and the command has no --subscription
  AZC005 medium  az output captured into a variable without an explicit -o/--output
  AZC006 medium  new Linux function app on the legacy Consumption plan (--consumption-plan-location, plan SKU Y1);
                 use --flexconsumption-location
  AZC007 low     unquoted $VARIABLE in az arguments (bash only)
  AZC008 low     az output piped to jq where --query would do
  AZC009 low     secret-based service principal (`az ad sp create-for-rbac` without a certificate, or
                 `az login --service-principal` with a password); prefer federated credentials or certificates

Usage:
    python az_script_lint.py deploy.sh [more files or directories ...] [--json]

Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable input.
"""

import argparse
import json
import os
import re
import sys

EXTS = {".sh": "bash", ".bash": "bash", ".ps1": "pwsh"}
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}
AZ_RE = re.compile(r"(?:^|[\s;|&(=`])az\s+([a-z][\w-]*(?:\s+[a-z][\w-]*)*)")
MUTATING = {"create", "delete", "update", "set", "assign", "add", "remove", "purge", "deploy", "publish", "swap",
            "start", "stop", "restart", "import", "upload", "upload-batch", "config-zip", "renew", "regenerate",
            "invoke", "up", "run", "scale", "apply"}
NON_SUBSCRIPTION = {"account", "config", "extension", "bicep", "login", "logout", "upgrade", "cloud", "interactive"}
SECRET_FLAG_RE = re.compile(r"(?:--password|--client-secret|--secret|--admin-password|(?<![\w-])-p)(?:\s+|=)(['\"]?)([^\s'\"]+)\1")
CONN_SECRET_RE = re.compile(r"(AccountKey|SharedAccessKey)=(?!\$|\{)[A-Za-z0-9+/=]{8,}")
SAS_RE = re.compile(r"[?&]sig=(?!\$)[A-Za-z0-9%+/=]{10,}")


def logical_lines(text, shell):
    """Join continuation lines; yield (start_line_no, joined_text) with full-line comments dropped."""
    cont = "`" if shell == "pwsh" else "\\"
    buf, start = [], None
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not buf and line.lstrip().startswith("#"):
            continue
        if start is None:
            start = no
        if line.endswith(cont):
            buf.append(line[:-1])
            continue
        buf.append(line)
        yield start, " ".join(buf)
        buf, start = [], None
    if buf:
        yield start, " ".join(buf)


def az_commands(line):
    """Return list of (subcommand words, rest-of-command text) for each az invocation in a line."""
    out = []
    for m in AZ_RE.finditer(line):
        words = m.group(1).split()
        rest = line[m.start():]
        cut = re.search(r"\s(?:\||&&|;|\)\s)", rest)
        out.append((words, rest[:cut.start()] if cut else rest))
    return out


def unquoted_var(cmd):
    """True if a $VAR / ${VAR} expansion appears outside quotes."""
    state = None
    i = 0
    while i < len(cmd):
        c = cmd[i]
        if state is None:
            if c in "'\"":
                state = c
            elif c == "$" and i + 1 < len(cmd) and (cmd[i + 1] == "{" or cmd[i + 1].isalpha() or cmd[i + 1] == "_"):
                return True
        elif c == state:
            state = None
        elif c == "\\" and state == '"':
            i += 1
        i += 1
    return False


def lint_text(path, text, shell):
    findings = []

    def add(code, sev, line, msg):
        findings.append({"code": code, "severity": sev, "path": path, "line": line, "message": msg})

    lines = list(logical_lines(text, shell))
    commands = [(no, line, words, cmd) for no, line in lines for words, cmd in az_commands(line)]
    if not commands:
        return findings

    has_account_set = any(w[:2] == ["account", "set"] for _, _, w, _ in commands)
    if shell == "bash":
        strict = re.search(r"^\s*set\s+(-[a-zA-Z]*e[a-zA-Z]*|-o\s+errexit)", text, re.M)
        if not strict:
            add("AZC003", "medium", 1, "no `set -euo pipefail`: a failed az command won't stop the script")
    else:
        if not re.search(r"\$ErrorActionPreference\s*=\s*['\"]Stop['\"]", text, re.I):
            add("AZC003", "medium", 1, "no `$ErrorActionPreference = 'Stop'` (and check $LASTEXITCODE after az calls)")

    for no, line in lines:
        if CONN_SECRET_RE.search(line):
            add("AZC001", "high", no, "connection string with an account key in the script; use managed identity or Key Vault")
        if SAS_RE.search(line):
            add("AZC001", "high", no, "SAS signature in the script; generate short-lived SAS at runtime or use RBAC")

    reported_sub = False
    for no, line, words, cmd in commands:
        group = words[0] if words else ""
        verb = words[-1] if words else ""
        if group == "login":
            has_user = re.search(r"\s(-u|--username)\s", cmd)
            has_pw = re.search(r"\s(-p|--password)[\s=]", cmd)
            if has_user and has_pw and "--service-principal" not in cmd:
                add("AZC002", "high", no, "`az login` with username/password fails under MFA; use interactive, device code, "
                                          "OIDC or managed identity")
            elif "--service-principal" in cmd and has_pw and "--federated-token" not in cmd:
                add("AZC009", "low", no, "service principal login with a secret; prefer --federated-token or --certificate")
        for m in SECRET_FLAG_RE.finditer(cmd):
            value = m.group(2)
            if not value.startswith(("$", "@", "%")) and not (group == "login" and m.group(0).lstrip().startswith("-p")
                                                               and value.startswith("-")):
                add("AZC001", "high", no, f"literal secret passed on the command line ({m.group(0).split()[0].split('=')[0]})")
                break
        if group not in NON_SUBSCRIPTION and verb in MUTATING and not has_account_set \
                and "--subscription" not in cmd and not reported_sub:
            add("AZC004", "medium", no, f"`az {' '.join(words)}` changes resources but no subscription is pinned "
                                        "(add `az account set --subscription` or --subscription)")
            reported_sub = True
        if words[:2] == ["functionapp", "create"] and "--consumption-plan-location" in cmd:
            add("AZC006", "medium", no, "--consumption-plan-location creates a legacy Consumption app; use "
                                        "--flexconsumption-location (Flex Consumption)")
        if words[-2:] == ["plan", "create"] and re.search(r"--sku\s+['\"]?Y1\b", cmd, re.I):
            add("AZC006", "medium", no, "plan SKU Y1 is the legacy Consumption plan; create a Flex Consumption app instead")
        if words[:4] == ["ad", "sp", "create-for-rbac"] and not re.search(r"--create-cert|--cert\b", cmd):
            add("AZC009", "low", no, "`create-for-rbac` issues a client secret; prefer a federated credential or managed identity")
        if shell == "bash" and unquoted_var(cmd):
            add("AZC007", "low", no, "unquoted variable in az arguments; quote it (\"$VAR\")")

    for no, line in lines:
        captured = re.search(r"(?:=\s*\$\(|=\s*`)\s*az\s", line) if shell == "bash" else \
            re.search(r"\$[\w:]+\s*=\s*(?:\(\s*)?az\s", line)
        if captured and not re.search(r"\s(-o|--output)[\s=]", line):
            add("AZC005", "medium", no, "az output captured without -o/--output (tsv or json); `az config` may change the default")
        if re.search(r"\baz\s.*\|\s*jq\b", line):
            add("AZC008", "low", no, "piping az to jq; --query with -o tsv/json avoids the extra dependency")

    findings.sort(key=lambda f: (f["line"], SEVERITY_ORDER[f["severity"]], f["code"]))
    return findings


def collect(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                files += [os.path.join(root, n).replace(os.sep, "/") for n in sorted(names) if os.path.splitext(n)[1].lower() in EXTS]
        else:
            files.append(p)
    return files


def main():
    ap = argparse.ArgumentParser(description="Lint bash/PowerShell scripts that call the Azure CLI.")
    ap.add_argument("paths", nargs="+", help=".sh/.bash/.ps1 files or directories")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args()

    findings, bad = [], False
    for f in collect(args.paths):
        shell = EXTS.get(os.path.splitext(f)[1].lower())
        if shell is None:
            print(f"error: {f}: not a .sh/.bash/.ps1 file", file=sys.stderr)
            bad = True
            continue
        try:
            with open(f, encoding="utf-8-sig") as fh:
                text = fh.read()
        except OSError as e:
            print(f"error: cannot read {f}: {e}", file=sys.stderr)
            bad = True
            continue
        findings += lint_text(f, text, shell)
    if bad:
        return 2

    counts = {s: sum(1 for x in findings if x["severity"] == s) for s in SEVERITY_ORDER}
    if args.json:
        print(json.dumps({"findings": findings, "counts": counts}, indent=2))
    else:
        for x in findings:
            print(f"{x['code']} [{x['severity']}] {x['path']}:{x['line']}: {x['message']}")
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
