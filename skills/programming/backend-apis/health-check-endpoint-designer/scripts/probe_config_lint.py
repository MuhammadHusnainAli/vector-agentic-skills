#!/usr/bin/env python3
"""Lint health probe configuration in Kubernetes manifests and Azure Container Apps YAML.

Reads Kubernetes workloads (Deployment, StatefulSet, DaemonSet, Pod: containers[].livenessProbe / readinessProbe /
startupProbe) and Container Apps YAML (template.containers[].probes[] with type Liveness / Readiness / Startup).
Standard library only: a small YAML reader that covers block mappings, lists, scalars, flow lists and multiple
documents (no anchors or tags).

Defaults applied when a field is missing: periodSeconds 10, timeoutSeconds 1, failureThreshold 3, initialDelaySeconds 0
(Kubernetes; Container Apps uses the same defaults for most fields).

Checks:
  HCK001 high    serving container has no readiness probe: traffic reaches it before it is ready and during shutdown
  HCK002 high    liveness probe path looks like a dependency check (/health/db, /ready, /deps, /full ...): a database
                 outage restarts every pod and turns a partial outage into a total one
  HCK003 medium  liveness and readiness probes hit the same endpoint: readiness should reflect dependencies and
                 draining, liveness only whether the process is stuck
  HCK004 medium  timeoutSeconds >= periodSeconds: probes overlap and a slow endpoint piles up checks
  HCK005 medium  liveness gives up in under 10 s (failureThreshold x periodSeconds): GC pauses or load spikes restart pods
  HCK006 medium  liveness initialDelaySeconds > 30 without a startupProbe: use a startupProbe for slow starts instead
  HCK007 low     liveness probe with no initial delay and no startupProbe: a slow start can be killed in a restart loop
  HCK008 low     no preStop hook and default terminationGracePeriodSeconds (Kubernetes): in-flight requests can be cut
                 while endpoints are still being removed

Usage:
    python probe_config_lint.py k8s/deployment.yaml
    python probe_config_lint.py containerapp.yaml --json

Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable or unparsable input.
"""

import argparse
import json
import re
import sys

DEP_PATH = re.compile(r"(db|database|redis|deps|dependenc|ready|readiness|full|deep|downstream|upstream|sql|cache)", re.I)
WORKLOADS = {"Deployment", "StatefulSet", "DaemonSet", "Pod", "ReplicaSet", "Job", "CronJob"}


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


# ----------------------------------------------------------------------------- probe extraction
def find_containers(node, flavour):
    """Yield (container_map, pod_spec_map) for every containers list under node."""
    if isinstance(node, dict):
        if isinstance(node.get("containers"), list):
            for c in node["containers"]:
                if isinstance(c, dict):
                    yield c, node
        for k, v in node.items():
            if k != "containers":
                yield from find_containers(v, flavour)
    elif isinstance(node, list):
        for v in node:
            yield from find_containers(v, flavour)


def probes_of(c):
    """Return {'liveness': map, 'readiness': map, 'startup': map} for k8s or Container Apps containers."""
    out = {}
    for kind in ("liveness", "readiness", "startup"):
        p = c.get(f"{kind}Probe")
        if isinstance(p, dict):
            out[kind] = p
    for p in c.get("probes") or []:
        if isinstance(p, dict) and isinstance(p.get("type"), str):
            out[p["type"].lower()] = p
    return out


def endpoint(p):
    for k in ("httpGet", "httpget"):
        h = p.get(k)
        if isinstance(h, dict):
            return f"{h.get('path', '/')}:{h.get('port', '')}", str(h.get("path", "/"))
    t = p.get("tcpSocket")
    if isinstance(t, dict):
        return f"tcp:{t.get('port', '')}", ""
    e = p.get("exec")
    if isinstance(e, dict):
        return f"exec:{e.get('command')}", ""
    return None, ""


def num(p, key, default):
    v = p.get(key, default)
    return v if isinstance(v, (int, float)) else default


def lint(docs, path):
    findings = []

    def add(code, sev, line, msg):
        findings.append({"code": code, "severity": sev, "file": path, "line": line, "message": msg})

    for doc in docs:
        if not isinstance(doc, dict):
            continue
        kind = doc.get("kind")
        if kind and kind not in WORKLOADS and "properties" not in doc and "template" not in doc:
            continue
        flavour = "aca" if "properties" in doc or ("template" in doc and not kind) else "k8s"
        for c, pod in find_containers(doc, flavour):
            name = c.get("name", "?")
            line = getattr(c, "line", 0)
            pr = probes_of(c)
            serves = flavour == "aca" or bool(c.get("ports"))
            live, ready, start = pr.get("liveness"), pr.get("readiness"), pr.get("startup")
            if serves and not ready:
                add("HCK001", "high", line, f"container {name}: no readiness probe")
            if live:
                ll = getattr(live, "line", line)
                ep, lpath = endpoint(live)
                if lpath and DEP_PATH.search(lpath):
                    add("HCK002", "high", ll, f"container {name}: liveness probe {lpath} looks like a dependency check")
                if ready and ep and ep == endpoint(ready)[0]:
                    add("HCK003", "medium", ll, f"container {name}: liveness and readiness both use {lpath or ep}")
                period, fail = num(live, "periodSeconds", 10), num(live, "failureThreshold", 3)
                if period * fail < 10:
                    add("HCK005", "medium", ll, f"container {name}: liveness restarts after {period * fail:g}s "
                                                f"({fail} x {period}s); allow at least 10-30s")
                delay = num(live, "initialDelaySeconds", 0)
                if delay > 30 and not start:
                    add("HCK006", "medium", ll, f"container {name}: liveness initialDelaySeconds {delay} without a "
                                                "startupProbe; use a startupProbe")
                if delay == 0 and not start:
                    add("HCK007", "low", ll, f"container {name}: liveness starts immediately and there is no startupProbe")
            for kind_name, p in pr.items():
                if num(p, "timeoutSeconds", 1) >= num(p, "periodSeconds", 10):
                    add("HCK004", "medium", getattr(p, "line", line),
                        f"container {name}: {kind_name} timeoutSeconds {num(p, 'timeoutSeconds', 1)} >= "
                        f"periodSeconds {num(p, 'periodSeconds', 10)}")
            if flavour == "k8s" and serves and isinstance(pod, dict):
                lifecycle = c.get("lifecycle") if isinstance(c.get("lifecycle"), dict) else {}
                if "preStop" not in lifecycle and "terminationGracePeriodSeconds" not in pod:
                    add("HCK008", "low", line, f"container {name}: no preStop hook and default "
                                               "terminationGracePeriodSeconds; add a short preStop sleep and drain")
    return findings


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file", help="Kubernetes manifest or Container Apps YAML")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        with open(args.file, encoding="utf-8") as fh:
            docs = parse_yaml(fh.read())
    except (OSError, UnicodeDecodeError, ValueError) as e:
        print(f"error: {args.file}: {e}", file=sys.stderr)
        return 2
    findings = sorted(lint(docs, args.file), key=lambda f: (f["line"], f["code"]))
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
