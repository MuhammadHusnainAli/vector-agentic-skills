#!/usr/bin/env python3
"""Check an Azure App Service (Linux, Python) configuration export against a production baseline.

Input, either:
  * three files exported with the Azure CLI:
        az webapp show -g RG -n APP > site.json                       (httpsOnly, sku, kind)
        az webapp config show -g RG -n APP > config.json              (TLS, FTP, Always On, startup, health check)
        az webapp config appsettings list -g RG -n APP > settings.json
    and run:  python appservice_config_check.py --site site.json --config config.json --settings settings.json
  * or one combined JSON file {"site": {...}, "config": {...}, "appSettings": [...], "sku": "P0v3"}.
  (PowerShell: the same az commands with `| Out-File -Encoding utf8 site.json`.)

Checks:
  ASD001 high    httpsOnly is false
  ASD002 high    minTlsVersion below 1.2
  ASD003 medium  ftpsState AllAllowed (plain FTP enabled)
  ASD004 medium  alwaysOn false on a Standard/Premium/Isolated plan
  ASD005 medium  no healthCheckPath
  ASD006 high    FastAPI without a startup command on Python <= 3.13, a WSGI-only gunicorn command, or --reload
  ASD007 medium  code deployment without SCM_DO_BUILD_DURING_DEPLOYMENT=true
  ASD008 high    secret-looking app setting stored as plain text (not @Microsoft.KeyVault(...))
  ASD009 high    remote debugging enabled
  ASD010 medium  Python version past end of support (low when support ends within 180 days)

Usage:
    python appservice_config_check.py combined.json [--sku P0v3] [--framework fastapi] [--container] [--json]
    python appservice_config_check.py --config config.json [--site site.json] [--settings settings.json]

Exit codes: 0 no high/medium findings, 1 high/medium findings, 2 unreadable input or bad arguments.
"""

import argparse
import datetime as dt
import json
import re
import sys

PY_EOL = {"3.8": "2024-10-07", "3.9": "2025-10-31", "3.10": "2026-10-31", "3.11": "2027-10-31",
          "3.12": "2028-10-31", "3.13": "2029-10-31", "3.14": "2030-10-31"}
SECRET_NAME = re.compile(r"(PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY|ACCESS_?KEY|PRIVATE_?KEY|CONNECTION_?STRING|CONN_?STR|CREDENTIAL)", re.I)
SAFE_NAME = re.compile(r"(^APPLICATIONINSIGHTS_CONNECTION_STRING$|^WEBSITE_|^SCM_|^APPINSIGHTS_|_URL$|_URI$|_ENDPOINT$|_NAME$|_ID$|_HOST$)", re.I)
PRODUCTION_TIERS = ("S", "P", "I")


def load_json(path):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except OSError as e:
        raise ValueError(f"cannot read {path}: {e.strerror}")
    except json.JSONDecodeError as e:
        raise ValueError(f"{path}: invalid JSON ({e.msg} at line {e.lineno})")


def settings_dict(raw):
    """Accept the az list format [{"name","value","slotSetting"}] or a plain {name: value} mapping."""
    if raw is None:
        return None
    if isinstance(raw, dict):
        if "properties" in raw and isinstance(raw["properties"], dict):
            return dict(raw["properties"])
        return dict(raw)
    if isinstance(raw, list):
        return {i.get("name"): i.get("value") for i in raw if isinstance(i, dict) and i.get("name")}
    raise ValueError("app settings must be a list of {name, value} or a mapping")


def python_version(config):
    fx = str(config.get("linuxFxVersion") or "")
    m = re.match(r"(?i)python\|(\d+\.\d+)", fx)
    return m.group(1) if m else None


def tls_value(v):
    try:
        return float(str(v))
    except ValueError:
        return None


def check(site, config, settings, sku, framework, container, today):
    findings = []

    def add(code, sev, msg):
        findings.append({"code": code, "severity": sev, "message": msg})

    site = site or {}
    if site.get("httpsOnly") is False:
        add("ASD001", "high", "httpsOnly is false: HTTP requests are served; run az webapp update --https-only true")

    tls = tls_value(config.get("minTlsVersion", "1.2"))
    if tls is not None and tls < 1.2:
        add("ASD002", "high", f"minTlsVersion is {config.get('minTlsVersion')}; set 1.2 or higher")

    if str(config.get("ftpsState", "")).lower() == "allallowed":
        add("ASD003", "medium", "ftpsState is AllAllowed (plain FTP); set Disabled and deploy with az webapp deploy or CI")

    sku_name = (sku or (site.get("sku") if isinstance(site.get("sku"), str) else "") or "").strip()
    if config.get("alwaysOn") is False and sku_name[:1].upper() in PRODUCTION_TIERS and not sku_name.upper().startswith("SHARED"):
        add("ASD004", "medium", f"alwaysOn is false on {sku_name}: the app unloads when idle and the next request is slow")

    if not config.get("healthCheckPath"):
        add("ASD005", "medium", "no healthCheckPath: unhealthy instances keep receiving traffic; set it to a readiness endpoint")

    cmd = str(config.get("appCommandLine") or "").strip()
    pyver = python_version(config)
    if framework == "fastapi" and not container:
        if not cmd:
            if pyver and tuple(map(int, pyver.split("."))) <= (3, 13):
                add("ASD006", "high", f"FastAPI on Python {pyver} with no startup command: App Service only auto-detects "
                    "FastAPI on 3.14+; set e.g. gunicorn -w 2 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000 app.main:app")
        elif "gunicorn" in cmd and "uvicorn" not in cmd and "-k" not in cmd and "--worker-class" not in cmd:
            add("ASD006", "high", f"startup command {cmd!r} runs Gunicorn's WSGI worker; FastAPI needs -k uvicorn.workers.UvicornWorker")
    if "--reload" in cmd:
        add("ASD006", "high", "startup command uses --reload: development only; it restarts on file changes and wastes CPU")

    fx = str(config.get("linuxFxVersion") or "")
    is_container = container or fx.upper().startswith(("DOCKER|", "COMPOSE|", "SITECONTAINERS"))
    if settings is not None:
        if not is_container and str(settings.get("SCM_DO_BUILD_DURING_DEPLOYMENT", "")).lower() not in ("true", "1"):
            add("ASD007", "medium", "SCM_DO_BUILD_DURING_DEPLOYMENT is not true: source deployments won't install "
                "requirements (ModuleNotFoundError at startup)")
        for name in sorted(settings):
            value = settings[name]
            if not SECRET_NAME.search(name) or SAFE_NAME.search(name) or value in (None, ""):
                continue
            if not str(value).startswith("@Microsoft.KeyVault("):
                add("ASD008", "high", f"app setting {name} holds a plain-text secret; use a Key Vault reference "
                    "@Microsoft.KeyVault(SecretUri=...) or the app's managed identity")

    if config.get("remoteDebuggingEnabled") is True:
        add("ASD009", "high", "remote debugging is enabled; turn it off outside a debugging session")

    if pyver and not is_container:
        eol = PY_EOL.get(pyver)
        if eol:
            days = (dt.date.fromisoformat(eol) - today).days
            if days < 0:
                add("ASD010", "medium", f"Python {pyver} reached end of support on {eol}; move to 3.13 or 3.14")
            elif days <= 180:
                add("ASD010", "low", f"Python {pyver} support ends on {eol} ({days} days); plan the upgrade")
    return findings


def main():
    ap = argparse.ArgumentParser(description="Check an App Service configuration export against a production baseline.")
    ap.add_argument("combined", nargs="?", help='combined JSON {"site", "config", "appSettings", "sku"}')
    ap.add_argument("--site", help="output of az webapp show")
    ap.add_argument("--config", help="output of az webapp config show")
    ap.add_argument("--settings", help="output of az webapp config appsettings list")
    ap.add_argument("--sku", help="plan SKU, e.g. B1, S1, P0v3 (enables the Always On check)")
    ap.add_argument("--framework", choices=["fastapi", "flask", "django", "other"], default="fastapi")
    ap.add_argument("--container", action="store_true", help="custom-container app (skip Oryx and Python version checks)")
    ap.add_argument("--today", default="2026-12-31", help="date for end-of-support checks (YYYY-MM-DD)")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    args = ap.parse_args()

    try:
        today = dt.date.fromisoformat(args.today)
        if args.combined:
            data = load_json(args.combined)
            if not isinstance(data, dict) or not isinstance(data.get("config"), dict):
                raise ValueError(f'{args.combined}: expected an object with a "config" object')
            site, config = data.get("site") or {}, data["config"]
            settings = settings_dict(data.get("appSettings"))
            sku = args.sku or data.get("sku")
        elif args.config:
            config = load_json(args.config)
            site = load_json(args.site) if args.site else {}
            settings = settings_dict(load_json(args.settings)) if args.settings else None
            sku = args.sku
        else:
            ap.print_usage(sys.stderr)
            print("error: give a combined JSON file or --config", file=sys.stderr)
            return 2
        if not isinstance(config, dict):
            raise ValueError("config must be a JSON object")
        findings = check(site, config, settings, sku, args.framework, args.container, today)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    counts = {s: sum(f["severity"] == s for f in findings) for s in ("high", "medium", "low")}
    if args.json:
        print(json.dumps({"findings": findings, "summary": counts}, indent=2))
    else:
        for f in findings:
            print(f"{f['code']} [{f['severity']}] {f['message']}")
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
