#!/usr/bin/env python3
"""Compare two OpenAPI documents (before/after an upgrade or refactor) and report contract changes.

Dump each version with:
    python -c "import json; from app.main import app; print(json.dumps(app.openapi()))" > openapi.before.json

Resolves local $refs (#/components/...) and Pydantic's anyOf-with-null nullability, then compares operations,
parameters, request bodies and success responses.

Changes:
  OC001 high    operation removed (method + path)
  OC002 medium  operationId changed: generated SDK method names and MCP tool names change
  OC003 high    new required parameter, or a parameter became required
  OC004 high    parameter type changed or parameter moved location (query/header/path/cookie)
  OC005 high    request body: became required, new required property, or property type changed
  OC006 high    success (2xx) response status removed, or response property removed / type changed
  OC007 medium  response property became nullable or optional: clients that assume a value can break
  OC008 low     request property or optional parameter removed (clients sending it may get 422 with extra="forbid")
  OC009 info    operation added / optional parameter or response property added (non-breaking)

Usage:
    python openapi_compare.py openapi.before.json openapi.after.json
    python openapi_compare.py before.json after.json --json
    python openapi_compare.py before.json after.json --fail-on medium   # default: high and medium fail

Exit codes: 0 no breaking (high) or medium changes, 1 breaking or medium changes, 2 unreadable input.
"""

import argparse
import json
import sys

METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
SEV = {"info": 0, "low": 1, "medium": 2, "high": 3}


class Spec:
    def __init__(self, doc):
        self.doc = doc

    def resolve(self, node, depth=0):
        seen = 0
        while isinstance(node, dict) and "$ref" in node and seen < 20:
            ref = node["$ref"]
            if not ref.startswith("#/"):
                return {}
            cur = self.doc
            for part in ref[2:].split("/"):
                cur = cur.get(part.replace("~1", "/").replace("~0", "~"), {}) if isinstance(cur, dict) else {}
            node, seen = cur, seen + 1
        return node if isinstance(node, dict) else {}

    def type_label(self, schema, depth=0):
        s = self.resolve(schema)
        if depth > 6:
            return "..."
        for key in ("anyOf", "oneOf"):
            if key in s:
                return "|".join(sorted({self.type_label(x, depth + 1) for x in s[key]}))
        if "allOf" in s and len(s["allOf"]) == 1:
            return self.type_label(s["allOf"][0], depth + 1)
        t = s.get("type")
        if isinstance(t, list):
            return "|".join(sorted(t))
        if t == "array":
            return f"array[{self.type_label(s.get('items', {}), depth + 1)}]"
        if t:
            return t + (f":{s['format']}" if "format" in s and t in ("string", "integer", "number") else "")
        if "properties" in s:
            return "object"
        if "enum" in s:
            return "enum"
        return "any"

    def object_props(self, schema):
        """(properties dict, required set) for an object schema, following refs, nullable anyOf and allOf."""
        s = self.resolve(schema)
        for key in ("anyOf", "oneOf"):
            if key in s:
                non_null = [x for x in s[key] if self.resolve(x).get("type") != "null"]
                if len(non_null) == 1:
                    return self.object_props(non_null[0])
        if s.get("type") == "array":
            return self.object_props(s.get("items", {}))
        props, required = dict(s.get("properties", {})), set(s.get("required", []))
        for part in s.get("allOf", []):
            p, r = self.object_props(part)
            props.update(p)
            required |= r
        return props, required

    def operations(self):
        ops = {}
        for path, item in (self.doc.get("paths") or {}).items():
            item = self.resolve(item)
            shared = item.get("parameters", [])
            for m in METHODS:
                if m in item:
                    op = self.resolve(item[m])
                    params = {}
                    for p in shared + op.get("parameters", []):
                        p = self.resolve(p)
                        params[p.get("name")] = p
                    ops[(m.upper(), path)] = (op, params)
        return ops

    def body_schema(self, op):
        rb = self.resolve(op.get("requestBody", {}))
        content = rb.get("content", {})
        for ct in ("application/json", "multipart/form-data", "application/x-www-form-urlencoded"):
            if ct in content:
                return rb.get("required", False), content[ct].get("schema", {})
        return rb.get("required", False), (next(iter(content.values())).get("schema", {}) if content else None)

    def success_responses(self, op):
        out = {}
        for code, resp in (op.get("responses") or {}).items():
            if str(code).startswith("2"):
                resp = self.resolve(resp)
                content = resp.get("content", {})
                schema = (content.get("application/json") or next(iter(content.values()), {})).get("schema") if content else None
                out[str(code)] = schema
        return out


def compare(a, b):
    changes = []

    def add(code, sev, where, msg):
        changes.append({"code": code, "severity": sev, "operation": where, "message": msg})

    old_ops, new_ops = a.operations(), b.operations()
    for key in sorted(set(old_ops) - set(new_ops)):
        add("OC001", "high", f"{key[0]} {key[1]}", "operation removed")
    for key in sorted(set(new_ops) - set(old_ops)):
        add("OC009", "info", f"{key[0]} {key[1]}", "operation added")

    for key in sorted(set(old_ops) & set(new_ops)):
        where = f"{key[0]} {key[1]}"
        (op_a, pa), (op_b, pb) = old_ops[key], new_ops[key]
        if op_a.get("operationId") != op_b.get("operationId"):
            add("OC002", "medium", where, f"operationId {op_a.get('operationId')} -> {op_b.get('operationId')}")

        for name, p in pb.items():
            if name not in pa:
                if p.get("required"):
                    add("OC003", "high", where, f"new required {p.get('in')} parameter '{name}'")
                else:
                    add("OC009", "info", where, f"optional {p.get('in')} parameter '{name}' added")
                continue
            q = pa[name]
            if p.get("required") and not q.get("required"):
                add("OC003", "high", where, f"parameter '{name}' became required")
            if p.get("in") != q.get("in"):
                add("OC004", "high", where, f"parameter '{name}' moved {q.get('in')} -> {p.get('in')}")
            ta, tb = a.type_label(q.get("schema", {})), b.type_label(p.get("schema", {}))
            if ta != tb:
                add("OC004", "high", where, f"parameter '{name}' type {ta} -> {tb}")
        for name in pa:
            if name not in pb:
                add("OC008", "low", where, f"{pa[name].get('in')} parameter '{name}' removed")

        req_a, body_a = a.body_schema(op_a)
        req_b, body_b = b.body_schema(op_b)
        if body_b is not None:
            if req_b and not req_a:
                add("OC005", "high", where, "request body became required")
            props_a, required_a = a.object_props(body_a or {})
            props_b, required_b = b.object_props(body_b)
            for prop in sorted(required_b - required_a):
                add("OC005", "high", where, f"request property '{prop}' is now required")
            for prop in sorted(set(props_a) & set(props_b)):
                ta, tb = a.type_label(props_a[prop]), b.type_label(props_b[prop])
                if ta != tb:
                    add("OC005", "high", where, f"request property '{prop}' type {ta} -> {tb}")
            for prop in sorted(set(props_a) - set(props_b)):
                add("OC008", "low", where, f"request property '{prop}' removed")

        res_a, res_b = a.success_responses(op_a), b.success_responses(op_b)
        for code in sorted(set(res_a) - set(res_b)):
            add("OC006", "high", where, f"success response {code} removed (now {', '.join(sorted(res_b)) or 'none'})")
        for code in sorted(set(res_a) & set(res_b)):
            if res_a[code] is None or res_b[code] is None:
                continue
            ta, tb = a.type_label(res_a[code]), b.type_label(res_b[code])
            if ta != tb and not (tb.replace("|null", "") == ta):
                add("OC006", "high", where, f"{code} response type {ta} -> {tb}")
            props_a, required_a = a.object_props(res_a[code])
            props_b, required_b = b.object_props(res_b[code])
            for prop in sorted(set(props_a) - set(props_b)):
                add("OC006", "high", where, f"{code} response property '{prop}' removed")
            for prop in sorted(set(props_a) & set(props_b)):
                ta, tb = a.type_label(props_a[prop]), b.type_label(props_b[prop])
                if ta != tb:
                    if tb.split("|") and set(tb.split("|")) - {"null"} == set(ta.split("|")) - {"null"} and "null" in tb:
                        add("OC007", "medium", where, f"{code} response property '{prop}' became nullable")
                    else:
                        add("OC006", "high", where, f"{code} response property '{prop}' type {ta} -> {tb}")
            for prop in sorted((required_a - required_b) & set(props_b)):
                add("OC007", "medium", where, f"{code} response property '{prop}' is no longer required")
            for prop in sorted(set(props_b) - set(props_a)):
                add("OC009", "info", where, f"{code} response property '{prop}' added")
    return changes


def load(path):
    with open(path, encoding="utf-8") as f:
        try:
            doc = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"{path}: not valid JSON ({e})") from None
    if not isinstance(doc, dict) or "paths" not in doc:
        raise ValueError(f"{path}: not an OpenAPI document (no 'paths')")
    return Spec(doc)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before", help="OpenAPI JSON before the change")
    ap.add_argument("after", help="OpenAPI JSON after the change")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fail-on", choices=["high", "medium", "low"], default="medium",
                    help="lowest severity that makes the exit code 1 (default: medium)")
    args = ap.parse_args()
    try:
        a, b = load(args.before), load(args.after)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    changes = compare(a, b)
    counts = {s: sum(1 for c in changes if c["severity"] == s) for s in ("high", "medium", "low", "info")}
    if args.json:
        print(json.dumps({"changes": changes, "counts": counts}, indent=2))
    else:
        for c in sorted(changes, key=lambda c: (-SEV[c["severity"]], c["operation"], c["code"])):
            print(f"{c['code']} [{c['severity']}] {c['operation']}: {c['message']}")
        print(f"\n{counts['high']} breaking, {counts['medium']} potentially breaking, {counts['low']} minor, "
              f"{counts['info']} additive change(s)")
    failing = any(SEV[c["severity"]] >= SEV[args.fail_on] for c in changes)
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
