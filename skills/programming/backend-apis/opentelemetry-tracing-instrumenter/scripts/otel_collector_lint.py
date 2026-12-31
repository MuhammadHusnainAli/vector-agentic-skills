#!/usr/bin/env python3
"""Lint an OpenTelemetry Collector configuration for pipelines that drop data, run out of memory, leak PII or cost too much.

Reads the Collector YAML (receivers, processors, exporters, connectors, extensions, service.pipelines). Standard
library only: a small YAML reader that covers block mappings, lists, scalars and flow lists (no anchors, tags or
${env:...} expansion; values are read literally).

Checks:
  OTL001 high    a pipeline (or service.extensions) references a component that is not defined
  OTL002 medium  pipeline without batching: no batch processor and no exporter with sending_queue batch settings
  OTL003 medium  memory_limiter missing from a pipeline, or not the first processor
  OTL004 low     receiver, processor, exporter or connector defined but used by no pipeline
  OTL005 medium  debug exporter in a pipeline (skip with --allow-debug), or the removed logging exporter
  OTL006 medium  exporter sends with tls insecure: true to a non-local endpoint (telemetry in clear text)
  OTL007 low     traces pipeline without a sampling processor (tail_sampling or probabilistic_sampler)
  OTL008 medium  traces or logs pipeline does not delete, hash or redact sensitive attributes
                 (http.request.header.authorization, http.request.header.cookie, user.email) via an attributes,
                 transform or redaction processor

Usage:
    python otel_collector_lint.py otel-collector.yaml
    python otel_collector_lint.py collector-dev.yaml --allow-debug --json

Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable or unparsable input.
"""

import argparse
import json
import re
import sys

SENSITIVE = ("http.request.header.authorization", "http.request.header.cookie", "user.email")
LOCAL = re.compile(r"^(https?://)?(localhost|127\.0\.0\.1|\[::1\]|0\.0\.0\.0)(:\d+)?(/|$)")
KINDS = ("receivers", "processors", "exporters")


# ----------------------------------------------------------------------------- minimal YAML reader
class Map(dict):
    line = 0


def _strip_comment(s):
    out, q = [], None
    for i, ch in enumerate(s):
        if q:
            if ch == q:
                q = None
        elif ch in "'\"":
            q = ch
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            break
        out.append(ch)
    return "".join(out).rstrip()


def _scalar(v):
    v = v.strip()
    if not v:
        return None
    if v[0] in "'\"" and v[-1] == v[0]:
        return v[1:-1]
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in v[1:-1].split(",") if x.strip()]
    if v in ("{}",):
        return Map()
    low = v.lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if low in ("null", "~"):
        return None
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    return v


KEY = re.compile(r"""^("[^"]*"|'[^']*'|[^\s'"][^:]*?)\s*:(?:\s+(.*))?$""")


def parse_yaml(text):
    docs, cur = [], []
    for n, raw in enumerate(text.splitlines(), 1):
        if raw.strip() in ("---", "..."):
            docs.append(cur)
            cur = []
            continue
        if raw.lstrip().startswith("%"):
            continue
        cur.append((n, raw.replace("\t", "  ")))
    docs.append(cur)
    out = []
    for lines in docs:
        toks = []
        for n, raw in lines:
            s = _strip_comment(raw)
            if s.strip():
                toks.append([len(s) - len(s.lstrip()), s.strip(), n])
        if toks:
            val, _ = _block(toks, 0, toks[0][0])
            out.append(val)
    return out


def _is_item(t):
    return t[1] == "-" or t[1].startswith("- ")


def _block(toks, i, indent):
    return _list(toks, i, indent) if _is_item(toks[i]) else _map(toks, i, indent)


def _collect_text(toks, i, indent):
    parts = []
    while i < len(toks) and toks[i][0] > indent:
        parts.append(toks[i][1])
        i += 1
    return "\n".join(parts), i


def _map(toks, i, indent):
    d = Map()
    d.line = toks[i][2]
    while i < len(toks) and toks[i][0] == indent and not _is_item(toks[i]):
        m = KEY.match(toks[i][1])
        if not m:
            raise ValueError(f"line {toks[i][2]}: cannot parse {toks[i][1]!r}")
        key, rest = _scalar(m.group(1)), (m.group(2) or "").strip()
        line = toks[i][2]
        if rest in ("", "|", ">", "|-", ">-", "|+", ">+"):
            if rest:
                val, i = _collect_text(toks, i + 1, indent)
            elif i + 1 < len(toks) and (toks[i + 1][0] > indent or (toks[i + 1][0] == indent and _is_item(toks[i + 1]))):
                val, i = _block(toks, i + 1, toks[i + 1][0])
            else:
                val, i = None, i + 1
        else:
            val, i = _scalar(rest), i + 1
        if isinstance(val, Map):
            val.line = line
        d[key] = val
        while i < len(toks) and toks[i][0] > indent:   # stray deeper lines (unsupported syntax): skip
            i += 1
    return d, i


def _list(toks, i, indent):
    items = []
    while i < len(toks) and toks[i][0] == indent and _is_item(toks[i]):
        rest = toks[i][1][1:].strip()
        if not rest:
            if i + 1 < len(toks) and toks[i + 1][0] > indent:
                val, i = _block(toks, i + 1, toks[i + 1][0])
            else:
                val, i = None, i + 1
        elif KEY.match(rest) and not rest.startswith(("'", '"', "[", "{")):
            toks[i] = [indent + 2, rest, toks[i][2]]
            val, i = _map(toks, i, indent + 2)
        else:
            val, i = _scalar(rest), i + 1
        items.append(val)
    return items, i


# ----------------------------------------------------------------------------- collector checks
def ctype(name):
    return str(name).split("/", 1)[0]


def as_list(v):
    return v if isinstance(v, list) else []


def as_map(v):
    return v if isinstance(v, dict) else {}


def covered_keys(proc_name, proc_cfg):
    """Sensitive keys a processor deletes, hashes or redacts. Returns (set_of_keys, covers_everything)."""
    t = ctype(proc_name)
    cfg = as_map(proc_cfg)
    if t == "redaction":
        return set(), True
    keys = set()
    if t == "attributes":
        for a in as_list(cfg.get("actions")):
            a = as_map(a)
            if str(a.get("action", "")).lower() in ("delete", "hash"):
                if a.get("key"):
                    keys.add(str(a["key"]))
                pattern = a.get("pattern")
                if pattern:
                    keys |= {k for k in SENSITIVE if re.search(str(pattern), k)}
    if t == "transform":
        text = json.dumps(cfg)
        for k in SENSITIVE:
            if k in text and re.search(r"(delete_key|delete_matching_keys|SHA256|replace_pattern|set\()", text):
                keys.add(k)
    return keys, False


def lint(cfg, path, allow_debug):
    findings = []

    def add(code, sev, line, msg):
        findings.append({"code": code, "severity": sev, "file": path, "line": line, "message": msg})

    defined = {k: as_map(cfg.get(k)) for k in KINDS + ("connectors", "extensions")}
    service = as_map(cfg.get("service"))
    pipelines = as_map(service.get("pipelines"))
    sline = getattr(service, "line", 1)
    if not pipelines:
        add("OTL001", "high", sline, "service.pipelines is missing or empty: the collector does nothing")
    used = {k: set() for k in KINDS + ("connectors",)}

    for ext in as_list(service.get("extensions")):
        if ext not in defined["extensions"]:
            add("OTL001", "high", sline, f"service.extensions references undefined extension {ext}")

    for pname, p in pipelines.items():
        p = as_map(p)
        pline = getattr(p, "line", sline)
        signal = ctype(pname)
        procs = [str(x) for x in as_list(p.get("processors"))]
        exps = [str(x) for x in as_list(p.get("exporters"))]
        for kind in KINDS:
            for comp in as_list(p.get(kind)):
                comp = str(comp)
                if comp in defined[kind]:
                    used[kind].add(comp)
                elif kind in ("receivers", "exporters") and comp in defined["connectors"]:
                    used["connectors"].add(comp)
                else:
                    add("OTL001", "high", pline, f"pipeline {pname} references undefined {kind[:-1]} {comp}")
        batching = any(ctype(x) == "batch" for x in procs) or any(
            "batch" in as_map(as_map(defined["exporters"].get(e)).get("sending_queue")) for e in exps)
        if not batching:
            add("OTL002", "medium", pline, f"pipeline {pname} has no batch processor or exporter sending_queue batching")
        ml = [i for i, x in enumerate(procs) if ctype(x) == "memory_limiter"]
        if not ml:
            add("OTL003", "medium", pline, f"pipeline {pname} has no memory_limiter processor")
        elif ml[0] != 0:
            add("OTL003", "medium", pline, f"pipeline {pname}: memory_limiter is not the first processor")
        for e in exps:
            t = ctype(e)
            if t == "logging":
                add("OTL005", "medium", pline, f"pipeline {pname} uses the removed logging exporter; use debug (dev only)")
            elif t == "debug" and not allow_debug:
                add("OTL005", "medium", pline, f"pipeline {pname} exports to debug; keep it out of production pipelines")
        if signal == "traces" and not any(ctype(x) in ("tail_sampling", "probabilistic_sampler") for x in procs):
            add("OTL007", "low", pline, f"pipeline {pname} keeps every trace (no tail_sampling or probabilistic_sampler)")
        if signal in ("traces", "logs"):
            keys, everything = set(), False
            for x in procs:
                k, all_ = covered_keys(x, defined["processors"].get(x))
                keys |= k
                everything |= all_
            missing = [k for k in SENSITIVE if k not in keys]
            if not everything and missing:
                add("OTL008", "medium", pline, f"pipeline {pname} does not delete/hash/redact {', '.join(missing)}")

    for kind in KINDS + ("connectors",):
        for name, comp in defined[kind].items():
            if name not in used[kind]:
                add("OTL004", "low", getattr(comp, "line", getattr(defined[kind], "line", 1)), f"{kind[:-1]} {name} is defined but not used in any pipeline")

    for name, comp in defined["exporters"].items():
        comp = as_map(comp)
        endpoint = str(comp.get("endpoint", ""))
        if as_map(comp.get("tls")).get("insecure") is True and endpoint and not LOCAL.match(endpoint):
            add("OTL006", "medium", getattr(comp, "line", 1),
                f"exporter {name} sends to {endpoint} with tls insecure: true")
    return findings


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file", help="OpenTelemetry Collector configuration YAML")
    ap.add_argument("--allow-debug", action="store_true", help="do not flag the debug exporter (development configs)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        with open(args.file, encoding="utf-8") as fh:
            docs = parse_yaml(fh.read())
    except (OSError, UnicodeDecodeError, ValueError) as e:
        print(f"error: {args.file}: {e}", file=sys.stderr)
        return 2
    if not docs or not isinstance(docs[0], dict):
        print(f"error: {args.file}: expected a YAML mapping at the top level", file=sys.stderr)
        return 2
    findings = sorted(lint(docs[0], args.file, args.allow_debug), key=lambda f: (f["line"], f["code"], f["message"]))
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
