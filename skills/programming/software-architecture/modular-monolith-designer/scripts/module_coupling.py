#!/usr/bin/env python3
"""Module dependency graph for a codebase: cycles, coupling metrics and imports that bypass a module's public API.

Modules are the directories `--depth` levels below `--root` (default 1: src/billing, src/orders, ...). Imports are read
from Python, JavaScript/TypeScript, Java and Go files and resolved to modules:
  - relative imports (Python `from ..billing import x`, JS `../billing`) by path
  - absolute imports after stripping a `--prefix` (repeatable: `app.`, `@/`, `com.acme.shop.`, `github.com/acme/shop/internal/`)
  - Python/Java/Go imports whose first segment is a module name

Metrics per module (Robert C. Martin):
  Ca  afferent coupling: modules that depend on it          Ce  efferent coupling: modules it depends on
  I   instability Ce/(Ca+Ce)                                 A   abstractness: abstract types / all types
  D   distance from the main sequence |A + I - 1|

Findings:
  MC001 error   dependency cycle between modules
  MC002 warning import reaches into another module's internals instead of its root or a public package (--public)
  MC003 warning stable module depends on a less stable one (Stable Dependencies Principle, margin 0.1)
  MC004 info    zone of pain (concrete and heavily depended on) or zone of uselessness (abstract, nobody uses it)

Usage:
    python module_coupling.py --root src
    python module_coupling.py --root src/main/java/com/acme/shop --prefix com.acme.shop. --json
    python module_coupling.py --root src --prefix @/ --public api,contracts --dot > modules.dot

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

PY_FROM = re.compile(r"^\s*from\s+(\.*)([\w.]*)\s+import\s", re.M)
PY_IMPORT = re.compile(r"^\s*import\s+([\w.]+(?:\s*,\s*[\w.]+)*)", re.M)
JS_IMPORT = re.compile(r"""(?:import|export)\s[^'"]*?from\s*['"]([^'"]+)['"]|import\s*\(?\s*['"]([^'"]+)['"]|require\(\s*['"]([^'"]+)['"]\s*\)""")
JAVA_IMPORT = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+)(?:\.\*)?\s*;", re.M)
GO_IMPORT_BLOCK = re.compile(r"^\s*import\s*\((.*?)\)", re.M | re.S)
GO_IMPORT_ONE = re.compile(r'^\s*import\s+(?:\w+\s+)?"([^"]+)"', re.M)
GO_PATH = re.compile(r'"([^"]+)"')

TYPES = {
    "py": (re.compile(r"^\s*class\s+\w+\s*(\(([^)]*)\))?\s*:", re.M), lambda m: bool(re.search(r"\b(ABC|Protocol|ABCMeta)\b", m.group(2) or ""))),
    "js": (re.compile(r"\b(abstract\s+class|class|interface)\s+[A-Z]\w*"), lambda m: m.group(1) != "class"),
    "java": (re.compile(r"\b(abstract\s+class|class|interface|enum|record)\s+[A-Z]\w*"), lambda m: m.group(1) in ("interface",) or m.group(1).startswith("abstract")),
    "go": (re.compile(r"^\s*type\s+\w+\s+(struct|interface)\b", re.M), lambda m: m.group(1) == "interface"),
}


def scan(root, depth, include_tests):
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for fn in sorted(filenames):
            lang = EXT.get(os.path.splitext(fn)[1])
            if not lang:
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), root).replace(os.sep, "/")
            if not include_tests and TEST_RE.search(rel):
                continue
            parts = rel.split("/")
            if len(parts) <= depth:
                continue
            files.append((rel, lang, "/".join(parts[:depth])))
    return files


def imports_of(text, lang):
    """Yield (spec, kind) with kind 'rel' (path relative to the file's directory) or 'abs'."""
    if lang == "py":
        for dots, name in PY_FROM.findall(text):
            if dots:
                up = "../" * (len(dots) - 1)
                yield ("./" + up + name.replace(".", "/")).rstrip("/") or ".", "rel"
            else:
                yield name, "abs"
        for group in PY_IMPORT.findall(text):
            for name in group.split(","):
                yield name.strip(), "abs"
    elif lang == "js":
        for m in JS_IMPORT.finditer(text):
            spec = m.group(1) or m.group(2) or m.group(3)
            yield spec, "rel" if spec.startswith(".") else "abs"
    elif lang == "java":
        for name in JAVA_IMPORT.findall(text):
            yield name, "abs"
    elif lang == "go":
        for block in GO_IMPORT_BLOCK.findall(text):
            for p in GO_PATH.findall(block):
                yield p, "abs"
        for p in GO_IMPORT_ONE.findall(text):
            yield p, "abs"


def resolve(spec, kind, lang, file_rel, prefixes, modules, depth):
    """Return (module, remainder segments) or None for external imports."""
    if kind == "rel":
        path = posixpath.normpath(posixpath.join(posixpath.dirname(file_rel), spec))
        if path.startswith(".."):
            return None
        segs = [s for s in path.split("/") if s and s != "."]
    else:
        stripped = None
        for p in prefixes:
            if spec.startswith(p):
                stripped = spec[len(p):]
                break
        if stripped is None:
            if lang == "js":
                return None
            stripped = spec
        sep = "/" if lang in ("js", "go") or "/" in stripped else "."
        segs = [s for s in stripped.split(sep) if s]
        if lang == "java" and segs:
            segs = segs[:-1]                      # drop the class name
    if len(segs) < depth:
        return None
    mod = "/".join(segs[:depth])
    if mod not in modules:
        return None
    rest = segs[depth:]
    if lang == "js" and rest and rest[-1] in ("index", "index.js", "index.ts"):
        rest = rest[:-1]
    if lang == "py" and rest and rest[-1] == "__init__":
        rest = rest[:-1]
    return mod, rest


def tarjan(nodes, edges):
    index, low, stack, on, out, counter = {}, {}, [], set(), [], [0]

    def strong(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        for w in sorted(edges.get(v, ())):
            if w not in index:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                on.discard(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1:
                out.append(sorted(comp))

    sys.setrecursionlimit(10000)
    for v in sorted(nodes):
        if v not in index:
            strong(v)
    return out


def cycle_path(comp, edges):
    """A readable cycle through the component: walk from its first node until returning."""
    start, path, seen = comp[0], [comp[0]], {comp[0]}
    cur = start
    while True:
        nxt = sorted(w for w in edges.get(cur, ()) if w in comp)
        back = [w for w in nxt if w == start]
        if back and len(path) > 1:
            return path + [start]
        fresh = [w for w in nxt if w not in seen]
        if not fresh:
            return path + [start]
        cur = fresh[0]
        seen.add(cur)
        path.append(cur)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", required=True, help="directory whose subdirectories are modules")
    ap.add_argument("--depth", type=int, default=1, help="directory levels that make a module (default 1)")
    ap.add_argument("--prefix", action="append", default=[], help="import prefix that maps to --root (repeatable)")
    ap.add_argument("--public", default="api,public,contracts,events", help="sub-packages other modules may import (default api,public,contracts,events)")
    ap.add_argument("--include-tests", action="store_true", help="include test files (excluded by default)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--dot", action="store_true", help="print a Graphviz graph instead of the report")
    a = ap.parse_args()
    if not os.path.isdir(a.root) or a.depth < 1:
        print(f"error: {a.root!r} is not a directory (or --depth < 1)", file=sys.stderr)
        return 2
    public = {p.strip() for p in a.public.split(",") if p.strip()}

    files = scan(a.root, a.depth, a.include_tests)
    modules = sorted({m for _, _, m in files})
    if not modules:
        print(f"error: no source files {a.depth} level(s) below {a.root}", file=sys.stderr)
        return 2
    nfiles = {m: 0 for m in modules}
    types = {m: [0, 0] for m in modules}
    weight, deep = {}, {}
    for rel, lang, mod in files:
        nfiles[mod] += 1
        with open(os.path.join(a.root, rel), encoding="utf-8", errors="replace") as f:
            text = f.read()
        rx, is_abstract = TYPES[lang]
        for m in rx.finditer(text):
            types[mod][1] += 1
            types[mod][0] += is_abstract(m)
        for spec, kind in imports_of(text, lang):
            r = resolve(spec, kind, lang, rel, a.prefix, set(modules), a.depth)
            if not r or r[0] == mod:
                continue
            target, rest = r
            weight[(mod, target)] = weight.get((mod, target), 0) + 1
            if rest and rest[0] not in public:
                deep.setdefault((mod, target), []).append((rel, spec))

    edges = {}
    for (s, t) in weight:
        edges.setdefault(s, set()).add(t)
    ca = {m: sum(1 for (s, t) in weight if t == m) for m in modules}
    ce = {m: len(edges.get(m, ())) for m in modules}
    inst = {m: (ce[m] / (ca[m] + ce[m]) if ca[m] + ce[m] else 0.0) for m in modules}
    abst = {m: (types[m][0] / types[m][1] if types[m][1] else 0.0) for m in modules}
    dist = {m: abs(abst[m] + inst[m] - 1) for m in modules}

    if a.dot:
        print("digraph modules {\n  rankdir=LR;\n  node [shape=box];")
        for (s, t), w in sorted(weight.items()):
            print(f'  "{s}" -> "{t}" [label="{w}"];')
        print("}")
        return 0

    findings = []
    for comp in tarjan(modules, edges):
        findings.append(("MC001", "error", "cycle: " + " -> ".join(cycle_path(comp, edges))))
    for (s, t), hits in sorted(deep.items()):
        rel, spec = hits[0]
        more = f" (+{len(hits) - 1} more)" if len(hits) > 1 else ""
        findings.append(("MC002", "warning", f"{s} imports {t} internals: {spec!r} in {rel}{more}; use {t}'s public API"))
    for (s, t) in sorted(weight):
        if inst[t] > inst[s] + 0.1:
            findings.append(("MC003", "warning", f"{s} (I={inst[s]:.2f}) depends on less stable {t} (I={inst[t]:.2f})"))
    for m in modules:
        if types[m][1] and abst[m] < 0.3 and inst[m] < 0.3 and ca[m] >= 2:
            findings.append(("MC004", "info", f"{m}: zone of pain (A={abst[m]:.2f}, I={inst[m]:.2f}, used by {ca[m]} modules): changes ripple widely"))
        elif types[m][1] and abst[m] > 0.7 and inst[m] > 0.7:
            findings.append(("MC004", "info", f"{m}: zone of uselessness (A={abst[m]:.2f}, I={inst[m]:.2f}): abstractions nobody depends on"))
    errors = sum(f[1] == "error" for f in findings)
    warnings = sum(f[1] == "warning" for f in findings)

    if a.json:
        print(json.dumps({
            "modules": [{"module": m, "files": nfiles[m], "ca": ca[m], "ce": ce[m], "instability": round(inst[m], 3),
                         "abstractness": round(abst[m], 3), "distance": round(dist[m], 3)} for m in modules],
            "dependencies": [{"from": s, "to": t, "imports": w} for (s, t), w in sorted(weight.items())],
            "findings": [{"code": c, "severity": sv, "message": msg} for c, sv, msg in findings],
            "errors": errors, "warnings": warnings}, indent=2))
    else:
        w = max(len("module"), *(len(m) for m in modules))
        print(f"{'module':<{w}}  files  Ca  Ce     I     A     D")
        for m in modules:
            print(f"{m:<{w}}  {nfiles[m]:>5}  {ca[m]:>2}  {ce[m]:>2}  {inst[m]:.2f}  {abst[m]:.2f}  {dist[m]:.2f}")
        print("\nDependencies:")
        for (s, t), n in sorted(weight.items()):
            print(f"  {s} -> {t} ({n} import{'s' if n != 1 else ''})")
        if not weight:
            print("  (none)")
        print()
        for c, sv, msg in findings:
            print(f"{c} [{sv}] {msg}")
        print(f"{len(modules)} modules, {errors} errors, {warnings} warnings")
    return 1 if errors or warnings else 0


if __name__ == "__main__":
    sys.exit(main())
