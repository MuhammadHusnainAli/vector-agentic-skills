#!/usr/bin/env python3
"""Lint an AWS Step Functions state machine definition (Amazon States Language, JSON or YAML).

Checks the top level and every nested Parallel branch and Map processor:
  AS001 error   StartAt missing or not a state in its States block
  AS002 error   Next / Default / Choices[].Next / Catch[].Next points to a state that does not exist
  AS003 error   state with neither Next nor End (Task, Pass, Wait, Parallel, Map), or with both
  AS004 error   States.ALL in Retry/Catch is not alone or not the last entry
  AS005 warning state unreachable from StartAt
  AS006 warning Task without Retry
  AS007 warning Task without Catch (failure ends the whole execution)
  AS008 warning .waitForTaskToken / activity Task without TimeoutSeconds or HeartbeatSeconds (waits up to a year)
  AS009 warning Map without MaxConcurrency, or MaxConcurrency 0 (unbounded fan-out hammers downstream systems)
  AS010 warning Choice without Default (no match fails with States.NoChoiceMatched)
  AS011 info    Retry relying on the default MaxAttempts (3), or with BackoffRate <= 1 (fixed interval, no backoff)

Usage:
    python asl_lint.py statemachine.asl.json
    python asl_lint.py definition.yaml --json

Exit codes: 0 no errors or warnings, 1 errors or warnings found, 2 unreadable input.
"""

import argparse
import json
import sys

TRANSITIONING = {"Task", "Pass", "Wait", "Parallel", "Map"}


def load(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        try:
            import yaml
        except ImportError:
            raise ValueError("not valid JSON (install PyYAML to read YAML)")
        return yaml.safe_load(text)


def check_all_last(entries, label, where, add):
    for i, e in enumerate(entries or []):
        errs = e.get("ErrorEquals", [])
        if "States.ALL" in errs and (len(errs) > 1 or i != len(entries) - 1):
            add("AS004", "error", where, f"{label}[{i}]: States.ALL must be the only error and the last entry")


def lint_machine(m, prefix, add):
    states = m.get("States")
    if not isinstance(states, dict) or not states:
        add("AS001", "error", prefix or "(root)", "no States defined")
        return
    start = m.get("StartAt")
    if start not in states:
        add("AS001", "error", prefix or "(root)", f"StartAt {start!r} is not a state")

    def name(s):
        return f"{prefix} > {s}" if prefix else s

    edges = {}
    for sname, st in states.items():
        where = name(sname)
        typ = st.get("Type")
        targets = []
        if st.get("Next"):
            targets.append(("Next", st["Next"]))
        if typ == "Choice":
            for i, c in enumerate(st.get("Choices", [])):
                if c.get("Next"):
                    targets.append((f"Choices[{i}].Next", c["Next"]))
            if st.get("Default"):
                targets.append(("Default", st["Default"]))
            else:
                add("AS010", "warning", where, "Choice has no Default: unmatched input fails with States.NoChoiceMatched")
        for i, c in enumerate(st.get("Catch", []) or []):
            if c.get("Next"):
                targets.append((f"Catch[{i}].Next", c["Next"]))
        for field, t in targets:
            if t not in states:
                add("AS002", "error", where, f"{field} -> {t!r} does not exist")
        edges[sname] = [t for _, t in targets if t in states]

        if typ in TRANSITIONING:
            has_next, has_end = "Next" in st, bool(st.get("End"))
            if has_next == has_end:
                add("AS003", "error", where, f"{typ} state needs exactly one of Next or End")

        check_all_last(st.get("Retry"), "Retry", where, add)
        check_all_last(st.get("Catch"), "Catch", where, add)

        if typ in ("Task", "Parallel", "Map"):
            for i, r in enumerate(st.get("Retry", []) or []):
                if "MaxAttempts" not in r or r.get("BackoffRate", 2.0) <= 1:
                    add("AS011", "info", where, f"Retry[{i}]: set MaxAttempts explicitly and BackoffRate > 1 (with JitterStrategy FULL)")

        if typ == "Task":
            res = str(st.get("Resource", ""))
            if not st.get("Retry"):
                add("AS006", "warning", where, "Task has no Retry (transient errors such as Lambda.TooManyRequestsException fail the execution)")
            if not st.get("Catch"):
                add("AS007", "warning", where, "Task has no Catch: a failure ends the execution without compensation")
            waits = res.endswith(".waitForTaskToken") or ":activity:" in res
            if waits and not ({"TimeoutSeconds", "TimeoutSecondsPath", "HeartbeatSeconds", "HeartbeatSecondsPath"} & st.keys()):
                add("AS008", "warning", where, "waits for a callback without TimeoutSeconds/HeartbeatSeconds (can hang for up to a year)")

        if typ == "Parallel":
            for i, b in enumerate(st.get("Branches", []) or []):
                lint_machine(b, f"{where} > Branch[{i}]", add)
        if typ == "Map":
            if "MaxConcurrencyPath" not in st and not st.get("MaxConcurrency"):
                add("AS009", "warning", where, "Map without MaxConcurrency (0/unset = unbounded parallelism)")
            proc = st.get("ItemProcessor") or st.get("Iterator")
            if proc:
                lint_machine(proc, f"{where} > ItemProcessor", add)

    seen, stack = set(), [start] if start in states else []
    while stack:
        s = stack.pop()
        if s in seen:
            continue
        seen.add(s)
        stack.extend(edges.get(s, []))
    if start in states:
        for sname in states:
            if sname not in seen:
                add("AS005", "warning", name(sname), "unreachable from StartAt")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("definition")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        m = load(a.definition)
        if not isinstance(m, dict):
            raise ValueError("definition must be an object")
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    findings = []
    lint_machine(m, "", lambda code, sev, where, msg: findings.append({"code": code, "severity": sev, "state": where, "message": msg}))
    order = {"error": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda f: (order[f["severity"]], f["code"], f["state"]))
    errors = sum(f["severity"] == "error" for f in findings)
    warnings = sum(f["severity"] == "warning" for f in findings)
    if a.json:
        print(json.dumps({"findings": findings, "errors": errors, "warnings": warnings}, indent=2))
    else:
        for f in findings:
            print(f"{f['code']} [{f['severity']}] {f['state']}: {f['message']}")
        print(f"{errors} errors, {warnings} warnings, {len(findings) - errors - warnings} info")
    return 1 if errors or warnings else 0


if __name__ == "__main__":
    sys.exit(main())
