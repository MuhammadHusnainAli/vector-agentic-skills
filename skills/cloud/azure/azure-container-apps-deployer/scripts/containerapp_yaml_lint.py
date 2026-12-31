#!/usr/bin/env python3
"""Lint an Azure Container Apps YAML file for production problems.

Reads the YAML written for `az containerapp create/update --yaml` or exported with
`az containerapp show -n <app> -g <rg> -o yaml`. Standard library only: a small indentation-based
parser covers the subset of YAML those files use (mappings, sequences, flow {..} and [..], scalars).

Checks:
  ACA001 high    ingress enabled but no container defines health probes (platform TCP defaults only)
  ACA002 medium  external ingress with minReplicas 0 or unset: the first request waits for a cold start
  ACA003 high    secret-looking env var set with a plain `value` instead of `secretRef`
  ACA004 high    registry authenticated with username/passwordSecretRef instead of a managed identity
  ACA005 medium  image tag `latest` or no tag/digest
  ACA006 medium  container without explicit resources.cpu and resources.memory
  ACA007 high    ingress targetPort differs from --expect-port
  ACA008 high    ingress allowInsecure: true
  ACA009 medium  maxReplicas 1 (no redundancy, cannot scale); low when unset (implicit platform default)
  ACA010 low     multiple revision mode without an ingress traffic section

Usage:
    python containerapp_yaml_lint.py app.yaml [--expect-port 8000] [--json]

Exit codes: 0 no high/medium findings, 1 high/medium findings, 2 unreadable or unparsable input.
"""

import argparse
import json
import re
import sys

SECRET_NAME = re.compile(r"(PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY|ACCESS_?KEY|PRIVATE_?KEY|CONNECTION_?STRING|CONN_?STR|CREDENTIAL)", re.I)
SAFE_SUFFIX = re.compile(r"(_URL|_URI|_ENDPOINT|_NAME|_ID|_HOST|_PATH|_FILE)$", re.I)
SECRET_VALUE = re.compile(r"(AccountKey=|SharedAccessKey=|Password=|sig=|-----BEGIN)", re.I)


class Node(dict):
    """Mapping that remembers the line of each key."""

    def __init__(self, line=0):
        super().__init__()
        self.line = line
        self.lines = {}


class Seq(list):
    def __init__(self, line=0):
        super().__init__()
        self.line = line


class ParseError(Exception):
    pass


def strip_comment(text):
    out, quote = [], None
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or text[i - 1] in " \t"):
            break
        out.append(ch)
    return "".join(out).rstrip()


def split_flow(body):
    parts, depth, quote, cur = [], 0, None, []
    for ch in body:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        parts.append("".join(cur).strip())
    return parts


def scalar(text, line):
    t = text.strip()
    if t.startswith("{") and t.endswith("}"):
        node = Node(line)
        for part in split_flow(t[1:-1]):
            if ":" not in part:
                raise ParseError(f"line {line}: bad flow mapping entry {part!r}")
            k, v = part.split(":", 1)
            node[k.strip().strip("\"'")] = scalar(v, line)
            node.lines[k.strip().strip("\"'")] = line
        return node
    if t.startswith("[") and t.endswith("]"):
        seq = Seq(line)
        seq.extend(scalar(p, line) for p in split_flow(t[1:-1]))
        return seq
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'":
        return t[1:-1]
    low = t.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~", ""):
        return None
    if re.fullmatch(r"-?\d+", t):
        return int(t)
    if re.fullmatch(r"-?\d+\.\d+", t):
        return float(t)
    return t


def key_value(text, line):
    m = re.match(r"""^("[^"]*"|'[^']*'|[^:]+?)\s*:(?:\s+(.*)|$)""", text)
    if not m:
        raise ParseError(f"line {line}: expected 'key: value', got {text!r}")
    return m.group(1).strip().strip("\"'"), (m.group(2) or "").strip()


def parse(lines, i, indent):
    """Parse the block whose lines have exactly `indent`; return (value, next index)."""
    if i >= len(lines):
        return None, i
    if lines[i][1].startswith("- ") or lines[i][1] == "-":
        seq = Seq(lines[i][2])
        while i < len(lines) and lines[i][0] == indent and (lines[i][1].startswith("- ") or lines[i][1] == "-"):
            _, text, ln = lines[i]
            rest = text[1:].strip()
            if not rest:
                value, i = parse(lines, i + 1, lines[i + 1][0]) if i + 1 < len(lines) and lines[i + 1][0] > indent else (None, i + 1)
                seq.append(value)
                continue
            if re.match(r"""^("[^"]*"|'[^']*'|[^:{\[]+?)\s*:(\s|$)""", rest) and not rest.startswith(("{", "[")):
                lines[i] = (indent + 2, rest, ln)       # the item is a mapping starting on this line
                value, i = parse(lines, i, indent + 2)
                seq.append(value)
            else:
                seq.append(scalar(rest, ln))
                i += 1
        return seq, i
    node = Node(lines[i][2])
    while i < len(lines) and lines[i][0] == indent:
        _, text, ln = lines[i]
        if text.startswith("- "):
            raise ParseError(f"line {ln}: sequence item where a mapping key was expected")
        key, rest = key_value(text, ln)
        node.lines[key] = ln
        if rest and rest not in ("|", ">", "|-", ">-"):
            node[key] = scalar(rest, ln)
            i += 1
        elif rest:  # block scalar: collect more-indented lines as text
            i += 1
            buf = []
            while i < len(lines) and lines[i][0] > indent:
                buf.append(lines[i][1])
                i += 1
            node[key] = "\n".join(buf)
        elif i + 1 < len(lines) and (lines[i + 1][0] > indent or
                                     (lines[i + 1][0] == indent and lines[i + 1][1].startswith("- "))):
            value, i = parse(lines, i + 1, lines[i + 1][0])
            node[key] = value
        else:
            node[key] = None
            i += 1
    if i < len(lines) and lines[i][0] > indent:
        raise ParseError(f"line {lines[i][2]}: unexpected indentation")
    return node, i


def load(text):
    lines = []
    for n, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise ParseError(f"line {n}: tab indentation")
        body = strip_comment(raw)
        if not body.strip() or body.strip() in ("---", "..."):
            continue
        lines.append((len(body) - len(body.lstrip()), body.strip(), n))
    if not lines:
        raise ParseError("empty document")
    value, i = parse(lines, 0, lines[0][0])
    if i != len(lines):
        raise ParseError(f"line {lines[i][2]}: could not parse")
    return value


def get(node, *keys):
    for k in keys:
        if not isinstance(node, dict):
            return None
        node = node.get(k)
    return node


def line_of(node, key=None):
    if isinstance(node, Node) and key in node.lines:
        return node.lines[key]
    return getattr(node, "line", 0)


def lint(doc, path, expect_port=None):
    findings = []

    def add(code, sev, line, msg):
        findings.append({"code": code, "severity": sev, "file": path, "line": line, "message": msg})

    if not isinstance(doc, dict):
        raise ParseError("top level is not a mapping")
    props = doc.get("properties") if isinstance(doc.get("properties"), dict) else doc
    config = props.get("configuration") or Node()
    template = props.get("template") or Node()
    ingress = config.get("ingress") if isinstance(config, dict) else None
    containers = template.get("containers") or [] if isinstance(template, dict) else []
    scale = template.get("scale") if isinstance(template, dict) else None

    if isinstance(ingress, dict) and containers and not any(isinstance(c, dict) and c.get("probes") for c in containers):
        add("ACA001", "high", line_of(config, "ingress"),
            "ingress is enabled but no container defines probes; add startup/readiness/liveness HTTP probes")

    external = isinstance(ingress, dict) and ingress.get("external") is True
    min_r = scale.get("minReplicas") if isinstance(scale, dict) else None
    if external and not min_r:
        where = line_of(scale, "minReplicas") if isinstance(scale, dict) else line_of(template)
        add("ACA002", "medium", where,
            f"external ingress with minReplicas {min_r if min_r is not None else 'unset'}: "
            "the first request after idle waits for a cold start; use minReplicas 1+ for user-facing apps")

    for c in containers:
        if not isinstance(c, dict):
            continue
        name = c.get("name", "?")
        for env in c.get("env") or []:
            if not isinstance(env, dict) or "value" not in env:
                continue
            ename, value = str(env.get("name", "")), env.get("value")
            looks_secret = (SECRET_NAME.search(ename) and not SAFE_SUFFIX.search(ename)) or \
                (isinstance(value, str) and SECRET_VALUE.search(value))
            if looks_secret and value not in (None, ""):
                add("ACA003", "high", line_of(env, "value"),
                    f"container {name}: env {ename} has a plain value; store it in configuration.secrets "
                    "(ideally a Key Vault reference) and use secretRef")
        image = str(c.get("image", ""))
        tail = image.rsplit("/", 1)[-1]
        if image and "@sha256:" not in image and (":" not in tail or tail.endswith(":latest")):
            add("ACA005", "medium", line_of(c, "image"),
                f"container {name}: image {image!r} uses latest or no tag; deploy an immutable tag or digest")
        res = c.get("resources")
        if not isinstance(res, dict) or res.get("cpu") in (None, "") or res.get("memory") in (None, ""):
            add("ACA006", "medium", line_of(c, "resources") if isinstance(res, dict) else line_of(c),
                f"container {name}: set resources.cpu and resources.memory explicitly")

    for reg in (config.get("registries") or []) if isinstance(config, dict) else []:
        if isinstance(reg, dict) and not reg.get("identity") and (reg.get("passwordSecretRef") or reg.get("username")):
            add("ACA004", "high", line_of(reg, "passwordSecretRef") if "passwordSecretRef" in reg else line_of(reg),
                f"registry {reg.get('server', '?')} uses username/password; pull with a managed identity "
                "(registries[].identity + AcrPull) and disable the ACR admin user")

    if isinstance(ingress, dict):
        port = ingress.get("targetPort")
        if expect_port is not None and port != expect_port:
            add("ACA007", "high", line_of(ingress, "targetPort"),
                f"ingress targetPort is {port}, but the app listens on {expect_port}")
        if ingress.get("allowInsecure") is True:
            add("ACA008", "high", line_of(ingress, "allowInsecure"),
                "ingress allowInsecure is true: plain HTTP is accepted; set it to false")

    max_r = scale.get("maxReplicas") if isinstance(scale, dict) else None
    if max_r == 1:
        add("ACA009", "medium", line_of(scale, "maxReplicas"),
            "maxReplicas is 1: no redundancy and no room to scale; use 2+ (and minReplicas 2 for zone resilience)")
    elif max_r is None and containers:
        add("ACA009", "low", line_of(scale) if isinstance(scale, dict) else line_of(template),
            "maxReplicas unset: the platform default applies; set it explicitly to cap cost and DB connections")

    mode = str(config.get("activeRevisionsMode", "")).lower() if isinstance(config, dict) else ""
    if mode == "multiple" and not (isinstance(ingress, dict) and ingress.get("traffic")):
        add("ACA010", "low", line_of(config, "activeRevisionsMode"),
            "multiple revision mode without ingress.traffic: define weights or labels so releases are deliberate")

    return findings


def main():
    ap = argparse.ArgumentParser(description="Lint an Azure Container Apps YAML file.")
    ap.add_argument("file", help="YAML file (az containerapp show -o yaml, or a --yaml template)")
    ap.add_argument("--expect-port", type=int, help="port the app listens on; checks ingress.targetPort")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    args = ap.parse_args()
    try:
        with open(args.file, encoding="utf-8") as fh:
            doc = load(fh.read())
        findings = lint(doc, args.file, args.expect_port)
    except OSError as e:
        print(f"error: cannot read {args.file}: {e.strerror}", file=sys.stderr)
        return 2
    except ParseError as e:
        print(f"error: {args.file}: {e}", file=sys.stderr)
        return 2

    findings.sort(key=lambda f: (f["line"], f["code"]))
    counts = {s: sum(f["severity"] == s for f in findings) for s in ("high", "medium", "low")}
    if args.json:
        print(json.dumps({"findings": findings, "summary": counts}, indent=2))
    else:
        for f in findings:
            print(f"{f['code']} [{f['severity']}] {f['file']}:{f['line']}: {f['message']}")
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
