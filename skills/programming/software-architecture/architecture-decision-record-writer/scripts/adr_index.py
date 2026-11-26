#!/usr/bin/env python3
"""Check an ADR folder and build its index (Nygard / adr-tools and MADR formats).

ADRs are Markdown files whose names start with a number (0001-use-postgres.md, ADR-012-...md). For each ADR the number,
title (first "# " heading), status (front matter "status:", a "## Status" section, or a "Status:" line) and date (front
matter or "Date:" line) are read.

Findings:
  AD001 error   duplicate ADR number
  AD002 warning gap in numbering
  AD003 error   relative Markdown link to a file that does not exist
  AD004 error   status Superseded without a link to the superseding ADR
  AD005 warning supersession not recorded both ways (A "superseded by" B, but B doesn't say "supersedes" A)
  AD006 warning missing section: Context, Decision or Consequences (MADR "Decision Outcome" counts as Decision)
  AD007 warning missing or non-standard status (proposed, accepted, rejected, deprecated, superseded)
  AD008 info    proposed for more than --stale-days days (needs a decision)
  AD009 error   --check: index block between <!-- adr-index:start --> and <!-- adr-index:end --> is out of date

Usage:
    python adr_index.py docs/adr                         # check and print findings
    python adr_index.py docs/adr --index                 # print the Markdown index table
    python adr_index.py docs/adr --update docs/adr/README.md   # rewrite the index block in place
    python adr_index.py docs/adr --check docs/adr/README.md --today 2026-11-27 --json

Exit codes: 0 no errors or warnings, 1 errors or warnings, 2 bad arguments.
"""

import argparse
import datetime as dt
import json
import os
import re
import sys

STATUSES = ("proposed", "accepted", "rejected", "deprecated", "superseded")
NAME_RE = re.compile(r"^(?:adr[-_]?)?(\d+)[-_ ].*\.md$", re.I)
LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)\s#]+)(#[^)\s]*)?\)")
START, END = "<!-- adr-index:start -->", "<!-- adr-index:end -->"


def parse(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    front = {}
    body = text
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            front[k.strip().lower()] = v.strip().strip("\"'")
        body = text[m.end():]
    title_m = re.search(r"^#\s+(.+)$", body, re.M)
    title = title_m.group(1).strip() if title_m else ""
    title = re.sub(r"^(?:ADR[-\s]?)?\d+[.:]?\s*[-:]?\s*", "", title, flags=re.I) or title

    status_text = front.get("status", "")
    if not status_text:
        sec = re.search(r"^#{2,3}\s*Status\s*\n+(.+?)(?=\n#|\Z)", body, re.M | re.S | re.I)
        if sec:
            status_text = sec.group(1).strip()
        else:
            line = re.search(r"^\s*\**Status\**\s*:\s*(.+)$", body, re.M | re.I)
            status_text = line.group(1).strip() if line else ""
    first = re.match(r"[\W_]*([A-Za-z]+)", status_text)
    status = first.group(1).lower() if first else ""

    date = front.get("date", "")
    if not date:
        dm = re.search(r"^\s*\**Date\**\s*:\s*(\d{4}-\d{2}-\d{2})", body, re.M | re.I)
        date = dm.group(1) if dm else ""

    headings = [h.lower() for h in re.findall(r"^#{2,4}\s+(.+?)\s*$", body, re.M)]
    links = [(m.group(1), m.group(2)) for m in LINK_RE.finditer(body)]
    sup_by = re.search(r"superseded\s+by[^\n]*?\]\(([^)\s#]+)", status_text + "\n" + body, re.I)
    return {"title": title, "status": status, "status_text": status_text, "date": date, "headings": headings,
            "links": links, "superseded_by": sup_by.group(1) if sup_by else None, "text": text}


def index_table(adrs):
    rows = ["| ADR | Title | Status | Date |", "|-----|-------|--------|------|"]
    for a in adrs:
        rows.append(f"| {a['number']:04d} | [{a['title']}]({a['file']}) | {a['status'].capitalize() or '?'} | {a['date'] or ''} |")
    return "\n".join(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--index", action="store_true", help="print the index table")
    ap.add_argument("--update", metavar="FILE", help="rewrite the index block in FILE (markers required)")
    ap.add_argument("--check", metavar="FILE", help="fail if the index block in FILE is out of date")
    ap.add_argument("--stale-days", type=int, default=30)
    ap.add_argument("--today", help="YYYY-MM-DD (default: today)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not os.path.isdir(a.folder):
        print(f"error: {a.folder!r} is not a directory", file=sys.stderr)
        return 2
    try:
        today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    except ValueError:
        print("error: --today must be YYYY-MM-DD", file=sys.stderr)
        return 2

    adrs = []
    for fn in sorted(os.listdir(a.folder)):
        m = NAME_RE.match(fn)
        if not m:
            continue
        info = parse(os.path.join(a.folder, fn))
        info.update({"number": int(m.group(1)), "file": fn})
        adrs.append(info)
    if not adrs:
        print(f"error: no numbered ADR files (e.g. 0001-title.md) in {a.folder}", file=sys.stderr)
        return 2
    adrs.sort(key=lambda x: (x["number"], x["file"]))

    findings = []
    add = lambda code, sev, where, msg: findings.append((code, sev, where, msg))
    nums = [x["number"] for x in adrs]
    for n in sorted({n for n in nums if nums.count(n) > 1}):
        add("AD001", "error", f"{n:04d}", "duplicate number: " + ", ".join(x["file"] for x in adrs if x["number"] == n))
    present = set(nums)
    missing = [n for n in range(min(present), max(present) + 1) if n not in present]
    if missing:
        add("AD002", "warning", a.folder, "missing numbers: " + ", ".join(f"{n:04d}" for n in missing))

    by_file = {x["file"]: x for x in adrs}
    for x in adrs:
        f = x["file"]
        for _, target in x["links"]:
            if re.match(r"^[a-z]+:", target) or target.startswith("/"):
                continue
            if not os.path.exists(os.path.normpath(os.path.join(a.folder, target))):
                add("AD003", "error", f, f"broken link to {target}")
        st = x["status"]
        if st not in STATUSES:
            add("AD007", "warning", f, f"status {x['status_text'] or '(none)'!r} is not one of {', '.join(STATUSES)}")
        if st == "superseded":
            if not x["superseded_by"]:
                add("AD004", "error", f, "superseded but no link to the superseding ADR")
            else:
                target = os.path.basename(x["superseded_by"])
                other = by_file.get(target)
                if other and not re.search(r"supersedes[^\n]*" + re.escape(f), other["text"], re.I):
                    add("AD005", "warning", f, f"superseded by {target}, but {target} doesn't say it supersedes {f}")
        hs = x["headings"]
        for name, keys in (("Context", ("context",)), ("Decision", ("decision",)), ("Consequences", ("consequence",))):
            if not any(any(k in h for k in keys) for h in hs):
                add("AD006", "warning", f, f"no {name} section")
        if st == "proposed" and x["date"]:
            try:
                age = (today - dt.date.fromisoformat(x["date"])).days
                if age > a.stale_days:
                    add("AD008", "info", f, f"proposed {age} days ago ({x['date']}): decide, reject or close")
            except ValueError:
                pass

    table = index_table(adrs)
    block = f"{START}\n{table}\n{END}"
    for target, mode in ((a.update, "update"), (a.check, "check")):
        if not target:
            continue
        try:
            with open(target, encoding="utf-8") as fh:
                content = fh.read()
        except OSError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        if START not in content or END not in content:
            print(f"error: {target} needs {START} and {END} markers", file=sys.stderr)
            return 2
        current = content[content.index(START):content.index(END) + len(END)]
        if mode == "update":
            if current != block:
                with open(target, "w", encoding="utf-8") as fh:
                    fh.write(content.replace(current, block))
        elif current != block:
            add("AD009", "error", target, "ADR index is out of date: run with --update")

    errors = sum(x[1] == "error" for x in findings)
    warnings = sum(x[1] == "warning" for x in findings)
    if a.json:
        print(json.dumps({"adrs": [{k: x[k] for k in ("number", "file", "title", "status", "date")} for x in adrs],
                          "findings": [{"code": c, "severity": s, "location": w, "message": m} for c, s, w, m in findings],
                          "errors": errors, "warnings": warnings}, indent=2))
    else:
        if a.index:
            print(table)
            print()
        counts = {s: sum(1 for x in adrs if x["status"] == s) for s in STATUSES}
        print(f"{len(adrs)} ADRs: " + ", ".join(f"{v} {k}" for k, v in counts.items() if v))
        for c, s, w, m in findings:
            print(f"{c} [{s}] {w}: {m}")
        print(f"{errors} errors, {warnings} warnings")
    return 1 if errors or warnings else 0


if __name__ == "__main__":
    sys.exit(main())
