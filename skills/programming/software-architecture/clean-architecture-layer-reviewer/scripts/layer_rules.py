#!/usr/bin/env python3
"""Check that source dependencies point inward across declared architecture layers (Clean / Onion / Hexagonal).

Layers are declared inner to outer with repeatable --layer NAME[=dir1,dir2]; a file belongs to the first layer whose
directory name appears in its path. A layer may import itself and any layer declared before it (inner layers).
Default layers when none are given:
  domain=domain,entities  ->  application=application,usecases,use_cases  ->
  adapters=adapters,infrastructure,infra,persistence,web,controllers,api  ->  main=main,bootstrap,config

Imports are read from Python, JavaScript/TypeScript, Java and Go. Internal imports are relative imports, imports
starting with a --prefix (stripped), or imports whose first segment is a top-level entry under --root.

Findings:
  LR001 error   import from an inner layer into an outer layer (dependency points outward)
  LR002 error   layer imports a forbidden external package (--forbid domain=sqlalchemy,fastapi)
  LR003 warning with --strict: a layer skips the next inner layer (adapters importing domain directly)
  LR004 info    source files that belong to no layer

Usage:
    python layer_rules.py --root src
    python layer_rules.py --root src --prefix @/ --forbid domain=@nestjs,typeorm,express --forbid application=express
    python layer_rules.py --root src/main/java/com/acme --prefix com.acme. --layer domain --layer application=app --layer adapters=adapter --json

Exit codes: 0 no errors or warnings, 1 errors or warnings, 2 bad arguments.
"""

import argparse
import json
import os
import posixpath
import re
import sys

EXT = {".py": "py", ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js", ".ts": "js", ".tsx": "js", ".java": "java", ".go": "go"}
SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build", "target", "vendor", ".next", "coverage"}
TEST_RE = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]*\.py$|_test\.(py|go)$|\.(test|spec)\.[jt]sx?$|Test\.java$")
DEFAULT_LAYERS = ["domain=domain,entities", "application=application,usecases,use_cases",
                  "adapters=adapters,infrastructure,infra,persistence,web,controllers,api", "main=main,bootstrap,config"]

PY_FROM = re.compile(r"^[ \t]*from[ \t]+(\.*)([\w.]*)[ \t]+import\b", re.M)
PY_IMPORT = re.compile(r"^[ \t]*import[ \t]+([\w.]+(?:[ \t]*,[ \t]*[\w.]+)*)", re.M)
JS_IMPORT = re.compile(r"""(?:import|export)\s[^'";]*?from\s*['"]([^'"]+)['"]|import\s*\(?\s*['"]([^'"]+)['"]|require\(\s*['"]([^'"]+)['"]\s*\)""")
JAVA_IMPORT = re.compile(r"^[ \t]*import[ \t]+(?:static[ \t]+)?([\w.]+)", re.M)
GO_BLOCK = re.compile(r"^[ \t]*import[ \t]*\((.*?)\)", re.M | re.S)
GO_ONE = re.compile(r'^[ \t]*import[ \t]+(?:\w+[ \t]+)?"([^"]+)"', re.M)
GO_PATH = re.compile(r'"([^"]+)"')


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def imports_of(text, lang):
    """Yield (line, spec, kind, shown) where kind is 'rel' or 'abs' and shown is the import as written."""
    if lang == "py":
        for m in PY_FROM.finditer(text):
            dots, name = m.group(1), m.group(2)
            if dots:
                yield line_of(text, m.start()), ("./" + "../" * (len(dots) - 1) + name.replace(".", "/")).rstrip("/"), "rel", dots + name
            else:
                yield line_of(text, m.start()), name, "abs", name
        for m in PY_IMPORT.finditer(text):
            for name in m.group(1).split(","):
                yield line_of(text, m.start()), name.strip(), "abs", name.strip()
    elif lang == "js":
        for m in JS_IMPORT.finditer(text):
            spec = m.group(1) or m.group(2) or m.group(3)
            yield line_of(text, m.start()), spec, "rel" if spec.startswith(".") else "abs", spec
    elif lang == "java":
        for m in JAVA_IMPORT.finditer(text):
            yield line_of(text, m.start()), m.group(1), "abs", m.group(1)
    elif lang == "go":
        for b in GO_BLOCK.finditer(text):
            for p in GO_PATH.finditer(b.group(1)):
                yield line_of(text, b.start(1) + p.start()), p.group(1), "abs", p.group(1)
        for m in GO_ONE.finditer(text):
            yield line_of(text, m.start()), m.group(1), "abs", m.group(1)


def internal_segments(spec, kind, lang, file_rel, prefixes, top_entries):
    """Segments of an internal import relative to root, or None when external."""
    if kind == "rel":
        path = posixpath.normpath(posixpath.join(posixpath.dirname(file_rel), spec))
        return None if path.startswith("..") else [s for s in path.split("/") if s and s != "."]
    for p in prefixes:
        if spec.startswith(p):
            rest = spec[len(p):]
            return [s for s in re.split(r"[./]" if lang in ("py", "java") else r"/", rest) if s]
    if lang == "js":
        return None
    segs = [s for s in re.split(r"[./]" if lang in ("py", "java") else r"/", spec) if s]
    return segs if segs and segs[0] in top_entries else None


def matches_package(spec, pkg):
    return spec == pkg or (spec.startswith(pkg) and (pkg[-1] in "./" or spec[len(pkg)] in "./"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", required=True)
    ap.add_argument("--layer", action="append", help="NAME[=dir1,dir2], repeat inner to outer")
    ap.add_argument("--prefix", action="append", default=[], help="import prefix that maps to --root (repeatable)")
    ap.add_argument("--forbid", action="append", default=[], help="LAYER=pkg1,pkg2 external packages a layer must not import")
    ap.add_argument("--strict", action="store_true", help="each layer may use only itself and the next inner layer")
    ap.add_argument("--include-tests", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not os.path.isdir(a.root):
        print(f"error: {a.root!r} is not a directory", file=sys.stderr)
        return 2

    order, dir_to_layer = [], {}
    for spec in a.layer or DEFAULT_LAYERS:
        name, _, dirs = spec.partition("=")
        name = name.strip()
        if not name or name in order:
            print(f"error: bad or duplicate layer {spec!r}", file=sys.stderr)
            return 2
        order.append(name)
        for d in (dirs.split(",") if dirs else [name]):
            dir_to_layer.setdefault(d.strip(), name)
    rank = {n: i for i, n in enumerate(order)}
    forbid = {}
    for spec in a.forbid:
        name, _, pkgs = spec.partition("=")
        if name not in rank or not pkgs:
            print(f"error: --forbid {spec!r}: unknown layer or no packages", file=sys.stderr)
            return 2
        forbid.setdefault(name, []).extend(p.strip() for p in pkgs.split(",") if p.strip())

    def layer_of(segments):
        for s in segments:
            if s in dir_to_layer:
                return dir_to_layer[s]
        return None

    top_entries = {os.path.splitext(e)[0] for e in os.listdir(a.root)}
    findings, counts, unlayered = [], {n: 0 for n in order}, []
    for dirpath, dirnames, filenames in os.walk(a.root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for fn in sorted(filenames):
            lang = EXT.get(os.path.splitext(fn)[1])
            if not lang:
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), a.root).replace(os.sep, "/")
            if not a.include_tests and TEST_RE.search(rel):
                continue
            src = layer_of(rel.split("/")[:-1])
            if src is None:
                unlayered.append(rel)
                continue
            counts[src] += 1
            with open(os.path.join(dirpath, fn), encoding="utf-8", errors="replace") as f:
                text = f.read()
            for line, spec, kind, shown in imports_of(text, lang):
                segs = internal_segments(spec, kind, lang, rel, a.prefix, top_entries)
                if segs is None:
                    for pkg in forbid.get(src, []):
                        if matches_package(spec, pkg):
                            findings.append(("LR002", "error", f"{rel}:{line}", f"{src} imports forbidden package {spec!r}"))
                    continue
                dst = layer_of(segs)
                if dst is None or dst == src:
                    continue
                if rank[dst] > rank[src]:
                    allowed = ", ".join(order[: rank[src] + 1])
                    findings.append(("LR001", "error", f"{rel}:{line}", f"{src} imports outer layer {dst} ({shown!r}); {src} may depend only on {allowed}"))
                elif a.strict and rank[dst] < rank[src] - 1:
                    findings.append(("LR003", "warning", f"{rel}:{line}", f"{src} skips {order[rank[src] - 1]} to import {dst} ({shown!r})"))
    if unlayered:
        sample = ", ".join(unlayered[:3]) + (f" (+{len(unlayered) - 3} more)" if len(unlayered) > 3 else "")
        findings.append(("LR004", "info", a.root, f"{len(unlayered)} file(s) in no layer: {sample}"))

    errors = sum(f[1] == "error" for f in findings)
    warnings = sum(f[1] == "warning" for f in findings)
    if a.json:
        print(json.dumps({"layers": [{"layer": n, "files": counts[n]} for n in order],
                          "findings": [{"code": c, "severity": s, "location": loc, "message": m} for c, s, loc, m in findings],
                          "errors": errors, "warnings": warnings}, indent=2))
    else:
        print("Layers (inner -> outer): " + " -> ".join(f"{n} ({counts[n]} files)" for n in order))
        for c, s, loc, m in findings:
            print(f"{c} [{s}] {loc}: {m}")
        print(f"{errors} errors, {warnings} warnings")
    return 1 if errors or warnings else 0


if __name__ == "__main__":
    sys.exit(main())
