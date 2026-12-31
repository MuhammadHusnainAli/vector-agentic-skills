#!/usr/bin/env python3
"""Lint GitHub Actions workflows and Azure Pipelines YAML that deploy Azure Function Apps.

Line-based (no YAML library needed). The file type is detected from its content: `jobs:` + `uses:` means GitHub
Actions, `stages:`/`steps:` + `task:` means Azure Pipelines.

Checks:
  AFP001 high    publish profile used (publish-profile input / *_PUBLISH_PROFILE secret): long-lived credential
  AFP002 high    azure/login without `id-token: write` permission (OIDC login fails)
  AFP003 medium  azure/login with a client secret (`creds:` JSON or client-secret) instead of OIDC
  AFP004 medium  old azure/login major version (v1/v2; current is v3)
  AFP005 medium  action not pinned to a version (no @ref, or @main/@master)
  AFP006 high    remote-build combined with scm-do-build-during-deployment / enable-oryx-build
  AFP007 high    Flex Consumption deployment using scm/oryx build settings or slots (unsupported on Flex)
  AFP008 high    AzureFunctionApp@1 (legacy task; @2 is required for Flex Consumption)
  AFP009 medium  no test step (pytest, unittest, tox, nox) before deploying
  AFP010 medium  deploy job not bound to an environment (no approvals or protection rules)
  AFP011 high    secret echoed to the log
  AFP012 medium  Python version in the pipeline differs from --python (the app's runtime version)
  AFP013 medium  Python packages built on a Windows or macOS runner (native wheels won't load on Linux)

Usage:
    python functions_workflow_lint.py .github/workflows/deploy.yml
    python functions_workflow_lint.py azure-pipelines.yml --python 3.13 --plan flex [--json]
    python functions_workflow_lint.py .github/workflows/      # every *.yml / *.yaml in the folder

Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable input or not a pipeline file.
"""

import argparse
import json
import os
import re
import sys

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}
USES_RE = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?([^'\"\s#]+)")
TASK_RE = re.compile(r"^\s*(?:-\s+)?task:\s*([A-Za-z]+)@(\d+)")
PY_VER_RE = re.compile(r"(?:python-version|PYTHON_VERSION|versionSpec|pythonVersion|runtimeStack)\s*:\s*['\"]?(?:PYTHON\|)?(3\.\d+)")
TEST_RE = re.compile(r"\b(pytest|unittest|tox|nox|PublishTestResults)\b")
SECRET_ECHO_RE = re.compile(r"\b(echo|Write-Host|Write-Output|printf)\b.*\$\{\{\s*secrets\.|\b(echo|Write-Host|printf)\b.*\$\((\w*(SECRET|PASSWORD|KEY|TOKEN)\w*)\)", re.I)


class Doc:
    def __init__(self, path, lines):
        self.path, self.lines = path, lines
        text = "\n".join(lines)
        if re.search(r"^jobs:\s*$", text, re.M) and "uses:" in text:
            self.kind = "github"
        elif re.search(r"^\s*(?:-\s+)?task:\s*\w+@\d", text, re.M) or re.search(r"^(stages|steps|jobs):", text, re.M):
            self.kind = "azure-pipelines"
        else:
            self.kind = None


def indent(line):
    return len(line) - len(line.lstrip(" "))


def github_jobs(lines):
    """Yield (name, start, end) for each job under the top-level jobs: key."""
    try:
        start = next(i for i, l in enumerate(lines) if re.match(r"^jobs:\s*$", l))
    except StopIteration:
        return []
    jobs, cur = [], None
    for i in range(start + 1, len(lines)):
        l = lines[i]
        if l.strip() and not l.startswith(" ") and not l.lstrip().startswith("#"):
            break
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", l)
        if m:
            if cur:
                jobs.append((cur[0], cur[1], i))
            cur = (m.group(1), i)
    if cur:
        jobs.append((cur[0], cur[1], len(lines)))
    return jobs


def lint_lines(path, lines, python=None, plan=None):
    findings = []

    def add(code, sev, line, msg):
        findings.append({"code": code, "severity": sev, "path": path, "line": line, "message": msg})

    doc = Doc(path, lines)
    if doc.kind is None:
        raise ValueError("not a GitHub Actions workflow or Azure Pipelines file")
    text = "\n".join(lines)
    has_oidc_perm = re.search(r"id-token:\s*write", text) is not None or re.search(r"permissions:\s*write-all", text)
    deploys = re.search(r"functions-action@|AzureFunctionApp@|config-zip|functionapp publish", text) is not None
    flex = plan == "flex" or re.search(r"isFlexConsumption:\s*true|sku:\s*flexconsumption|remote-build:\s*true", text, re.I)

    for n, line in enumerate(lines, 1):
        s = line.split("#", 1)[0] if not line.lstrip().startswith("run:") else line
        if re.search(r"publish-profile\s*:|PUBLISH_PROFILE|publishProfile", s, re.I):
            add("AFP001", "high", n, "publish profile is a long-lived credential; use OIDC (azure/login@v3 with a federated "
                                     "credential) or a workload-identity service connection")
        m = USES_RE.match(s)
        if m:
            ref = m.group(1)
            name, _, version = ref.partition("@")
            if not ref.startswith(("./", "docker://")) and (not version or version in ("main", "master", "latest")):
                add("AFP005", "medium", n, f"action '{ref}' is not pinned; use a release tag or commit SHA")
            if name.lower() == "azure/login":
                if not has_oidc_perm:
                    add("AFP002", "high", n, "azure/login without `permissions: id-token: write`; OIDC token requests fail")
                if re.fullmatch(r"v[12](\.\d+)*", version):
                    add("AFP004", "medium", n, f"azure/login@{version} is outdated; use azure/login@v3")
        if re.search(r"^\s*creds\s*:|client-secret\s*:|AZURE_CREDENTIALS", s):
            add("AFP003", "medium", n, "service principal secret used for login; switch to OIDC (client-id, tenant-id, "
                                       "subscription-id with a federated credential)")
        t = TASK_RE.match(s)
        if t and t.group(1) == "AzureFunctionApp" and t.group(2) == "1":
            add("AFP008", "high", n, "AzureFunctionApp@1 is legacy and can't deploy to Flex Consumption; use AzureFunctionApp@2")
        if SECRET_ECHO_RE.search(line):
            add("AFP011", "high", n, "secret written to the log; never echo secrets (masking misses transformed values)")
        if re.search(r"runs-on:\s*\[?\s*['\"]?(windows|macos)", s, re.I) or re.search(r"vmImage:\s*['\"]?(windows|macos)", s, re.I):
            if "pip install" in text:
                add("AFP013", "medium", n, "pip install on a Windows/macOS runner: native wheels won't load on Linux "
                                           "Functions hosts; build on ubuntu-latest or use remote build")
        v = PY_VER_RE.search(s)
        if v and python and v.group(1) != python:
            add("AFP012", "medium", n, f"pipeline uses Python {v.group(1)} but the app runs {python}; build with the "
                                       "runtime version")

    remote = [i for i, l in enumerate(lines, 1) if re.search(r"remote-build:\s*true", l)]
    scm = [i for i, l in enumerate(lines, 1) if re.search(r"(scm-do-build-during-deployment|enable-oryx-build):\s*true", l)]
    slots = [i for i, l in enumerate(lines, 1) if re.search(r"slot-name:|slotName:|deployToSlotOrASE:\s*true", l)]
    if remote and scm:
        add("AFP006", "high", scm[0], "remote-build can't be combined with scm-do-build-during-deployment / "
                                      "enable-oryx-build; Flex uses remote-build, other plans use the scm/oryx pair")
    elif flex and (scm or slots):
        add("AFP007", "high", (scm or slots)[0], "Flex Consumption doesn't support scm/oryx build settings or deployment "
                                                 "slots; use remote-build: true and deploy to the app itself")

    if deploys and not TEST_RE.search(text):
        add("AFP009", "medium", 1, "no test step found (pytest/unittest/tox/nox); run tests before deploying")

    if doc.kind == "github":
        for name, start, end in github_jobs(lines):
            block = "\n".join(lines[start:end])
            if re.search(r"functions-action@|config-zip|functionapp publish", block) and \
                    not re.search(r"^\s{4}environment:", block, re.M):
                add("AFP010", "medium", start + 1, f"deploy job '{name}' has no environment:; add one for approvals and "
                                                   "environment-scoped OIDC subjects")
    else:
        for n, line in enumerate(lines, 1):
            t = TASK_RE.match(line)
            if t and t.group(1) == "AzureFunctionApp":
                kind = None
                for j in range(n - 1, -1, -1):
                    mm = re.match(r"^\s*-\s*(job|deployment):", lines[j])
                    if mm:
                        kind = mm.group(1)
                        break
                if kind != "deployment":
                    add("AFP010", "medium", n, "AzureFunctionApp runs in a plain job; use a deployment job with "
                                               "environment: for approvals and history")
                break

    findings.sort(key=lambda x: (x["line"], SEVERITY_ORDER[x["severity"]], x["code"]))
    return findings


def lint_file(path, python=None, plan=None):
    with open(path, encoding="utf-8-sig") as fh:
        return lint_lines(path, fh.read().splitlines(), python, plan)


def main():
    ap = argparse.ArgumentParser(description="Lint Function App deployment pipelines (GitHub Actions, Azure Pipelines).")
    ap.add_argument("paths", nargs="+", help="workflow files or folders")
    ap.add_argument("--python", help="the app's Python runtime version, e.g. 3.13")
    ap.add_argument("--plan", choices=("flex", "premium", "dedicated", "consumption"), help="target hosting plan")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args()

    files = []
    for p in args.paths:
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                files += [os.path.join(root, n).replace(os.sep, "/") for n in sorted(names) if n.endswith((".yml", ".yaml"))]
        elif p.endswith((".yml", ".yaml")):
            files.append(p)
        else:
            print(f"error: {p}: not a .yml/.yaml file", file=sys.stderr)
            return 2
    if not files:
        print("error: no workflow files found", file=sys.stderr)
        return 2

    findings = []
    for f in files:
        try:
            findings += lint_file(f, args.python, args.plan)
        except OSError as e:
            print(f"error: cannot read {f}: {e}", file=sys.stderr)
            return 2
        except ValueError as e:
            print(f"error: {f}: {e}", file=sys.stderr)
            return 2

    counts = {s: sum(1 for x in findings if x["severity"] == s) for s in SEVERITY_ORDER}
    if args.json:
        print(json.dumps({"files": files, "findings": findings, "counts": counts}, indent=2))
    else:
        for x in findings:
            print(f"{x['code']} [{x['severity']}] {x['path']}:{x['line']}: {x['message']}")
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
