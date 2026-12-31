#!/usr/bin/env python3
"""Check an Azure Functions host.json (and optionally local.settings.json) against the hosting plan.

host.json checks (all reported as AFD011, severity varies):
  high    "version" is not "2.0"
  high    extension bundle range below 4.x (bundles v2/v3 are retired)
  high    functionTimeout above the plan maximum (Consumption: 10 minutes, -1 not allowed)
  medium  no extensionBundle (non-.NET apps need it for trigger/binding extensions)
  medium  unknown bundle id, or the Preview bundle (not for production)
  medium  --asgi given but extensions.http.routePrefix is not "" (FastAPI routes would sit under /api)
  low     Application Insights sampling disabled, or sampling that can drop requests/exceptions
  low     functionTimeout longer than 230 s while the app serves HTTP (--http): HTTP responses still cap at 230 s

local.settings.json checks (AFD010):
  high    value contains a real secret (AccountKey=, SharedAccessKey=, Password=, client secret) other than the
          well-known Azurite development key
  high    a .gitignore next to it does not ignore local.settings.json
  medium  no .gitignore next to it (can't tell whether it is committed)

Usage:
    python host_json_check.py host.json --plan flex
    python host_json_check.py host.json --plan consumption --asgi --local-settings local.settings.json [--json]
    python host_json_check.py host.json --local-settings local.settings.json --gitignore ../.gitignore

Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable input or invalid JSON.
"""

import argparse
import json
import os
import re
import sys

PLANS = ("flex", "premium", "dedicated", "container-apps", "consumption")
MAX_TIMEOUT_MIN = {"consumption": 10}
BUNDLE_IDS = {"Microsoft.Azure.Functions.ExtensionBundle", "Microsoft.Azure.Functions.ExtensionBundle.Preview"}
AZURITE_KEY = "Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw=="
SECRET_VALUE_RE = re.compile(r"(AccountKey|SharedAccessKey|Password|Pwd)=([^;]{6,})", re.I)
SECRET_NAME_RE = re.compile(r"(secret|password|apikey|api_key|accesskey)", re.I)
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def parse_timeout(value):
    """Return minutes (float), -1 for unbounded, or None if unparseable."""
    if str(value).strip() == "-1":
        return -1
    m = re.fullmatch(r"(?:(\d+)\.)?(\d{1,2}):(\d{2}):(\d{2})", str(value).strip())
    if not m:
        return None
    days, h, mi, s = (int(x) if x else 0 for x in m.groups())
    return days * 1440 + h * 60 + mi + s / 60


def bundle_major(version):
    m = re.match(r"\s*[\[(]\s*(\d+)", str(version))
    return int(m.group(1)) if m else None


def check_host(path, host, plan, asgi, http, add):
    if not isinstance(host, dict):
        add("AFD011", "high", path, "host.json must be a JSON object")
        return
    if host.get("version") != "2.0":
        add("AFD011", "high", path, f"\"version\" is {host.get('version')!r}; Functions 4.x requires \"2.0\"")

    bundle = host.get("extensionBundle")
    if not bundle:
        add("AFD011", "medium", path, "no extensionBundle; add {\"id\": \"Microsoft.Azure.Functions.ExtensionBundle\", "
                                      "\"version\": \"[4.0.0, 5.0.0)\"}")
    else:
        bid = bundle.get("id")
        if bid not in BUNDLE_IDS:
            add("AFD011", "medium", path, f"unknown extension bundle id {bid!r}")
        elif bid.endswith(".Preview"):
            add("AFD011", "medium", path, "Preview extension bundle: breaking changes without notice; not for production")
        major = bundle_major(bundle.get("version", ""))
        if major is None:
            add("AFD011", "medium", path, f"cannot parse extension bundle version {bundle.get('version')!r}")
        elif major < 4:
            add("AFD011", "high", path, f"extension bundle {bundle.get('version')} is retired; use [4.0.0, 5.0.0)")

    if "functionTimeout" in host:
        minutes = parse_timeout(host["functionTimeout"])
        limit = MAX_TIMEOUT_MIN.get(plan)
        if minutes is None:
            add("AFD011", "high", path, f"functionTimeout {host['functionTimeout']!r} is not hh:mm:ss or -1")
        elif limit is not None and (minutes == -1 or minutes > limit):
            add("AFD011", "high", path, f"functionTimeout {host['functionTimeout']} exceeds the {plan} plan maximum of "
                                        f"{limit} minutes")
        elif http and (minutes == -1 or minutes * 60 > 230):
            add("AFD011", "low", path, f"functionTimeout {host['functionTimeout']} but HTTP responses still cap at 230 s; "
                                       "move long work to a queue or Durable Functions")

    ai = (host.get("logging") or {}).get("applicationInsights") or {}
    sampling = ai.get("samplingSettings")
    if isinstance(sampling, dict):
        if sampling.get("isEnabled") is False:
            add("AFD011", "low", path, "Application Insights sampling disabled: telemetry cost grows with traffic")
        else:
            excluded = str(sampling.get("excludedTypes", ""))
            if "Request" not in excluded or "Exception" not in excluded:
                add("AFD011", "low", path, "sampling can drop requests/exceptions; set excludedTypes to \"Request;Exception\"")

    if asgi:
        prefix = ((host.get("extensions") or {}).get("http") or {}).get("routePrefix")
        if prefix != "":
            add("AFD011", "medium", path, f"ASGI/WSGI app but extensions.http.routePrefix is {prefix!r} (default 'api'); "
                                          "set it to \"\" so framework routes match")


def check_local_settings(path, add, gitignore=None):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: cannot read {path}: {e}", file=sys.stderr)
        return False
    values = data.get("Values", {}) if isinstance(data, dict) else {}
    for name, value in values.items():
        v = str(value)
        if v.startswith("@Microsoft.KeyVault(") or not v:
            continue
        m = SECRET_VALUE_RE.search(v)
        if m and m.group(2).strip() != AZURITE_KEY:
            add("AFD010", "high", path, f"'{name}' contains a real {m.group(1)}; use identity-based settings "
                                        f"({name}__accountName / __fullyQualifiedNamespace) with your az login")
        elif not m and SECRET_NAME_RE.search(name) and len(v) >= 8:
            add("AFD010", "high", path, f"'{name}' looks like a secret; keep it in Key Vault, not in local.settings.json")
    gitignore = gitignore or os.path.join(os.path.dirname(os.path.abspath(path)), ".gitignore")
    if os.path.exists(gitignore):
        with open(gitignore, encoding="utf-8") as fh:
            patterns = [line.strip() for line in fh if line.strip() and not line.startswith("#")]
        if not any(p.lstrip("/") in ("local.settings.json", "*.settings.json") for p in patterns):
            add("AFD010", "high", path, f"{os.path.basename(gitignore)} doesn't ignore local.settings.json; it will be committed")
    else:
        add("AFD010", "medium", path, "no .gitignore next to local.settings.json; make sure it is never committed")
    return True


def main():
    ap = argparse.ArgumentParser(description="Check host.json and local.settings.json for an Azure Functions app.")
    ap.add_argument("host_json", help="path to host.json")
    ap.add_argument("--plan", choices=PLANS, default="flex", help="hosting plan (default flex)")
    ap.add_argument("--asgi", action="store_true", help="the app is an AsgiFunctionApp/WsgiFunctionApp (FastAPI etc.)")
    ap.add_argument("--http", action="store_true", help="the app serves HTTP triggers")
    ap.add_argument("--local-settings", help="also check this local.settings.json")
    ap.add_argument("--gitignore", help=".gitignore to check (default: the one next to local.settings.json)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args()

    findings = []

    def add(code, sev, path, msg):
        findings.append({"code": code, "severity": sev, "path": path, "message": msg})

    try:
        with open(args.host_json, encoding="utf-8-sig") as fh:
            host = json.load(fh)
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: cannot read {args.host_json}: {e}", file=sys.stderr)
        return 2
    check_host(args.host_json, host, args.plan, args.asgi, args.http or args.asgi, add)
    if args.local_settings and not check_local_settings(args.local_settings, add, args.gitignore):
        return 2

    findings.sort(key=lambda x: (SEVERITY_ORDER[x["severity"]], x["path"]))
    counts = {s: sum(1 for x in findings if x["severity"] == s) for s in SEVERITY_ORDER}
    if args.json:
        print(json.dumps({"plan": args.plan, "findings": findings, "counts": counts}, indent=2))
    else:
        for x in findings:
            print(f"{x['code']} [{x['severity']}] {x['path']}: {x['message']}")
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low "
              f"(plan: {args.plan})")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
