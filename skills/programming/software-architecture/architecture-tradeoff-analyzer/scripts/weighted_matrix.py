#!/usr/bin/env python3
"""Weighted decision matrix with knock-out criteria and sensitivity: how much would a weight or score have to change
for a different option to win?

Input CSV (header: criterion, weight, then one column per option; scores 0..--scale):
    criterion,weight,PostgreSQL,DynamoDB,MongoDB
    Transactions,5,5,2,3
    Team experience,3,5,2,3
    Managed operations,must>=3,4,5,4         <- knock-out: options scoring below 3 are eliminated (not weighted)

  total(o)        = sum(weight x score) ; shown as % of the maximum possible (sum(weight) x scale)
  weight to flip  = for each criterion and challenger: the new weight at which the challenger ties the winner
                    (D / (score_winner - score_challenger) change; weights must stay >= 0)
  score to flip   = the winner's score drop on one criterion that makes it tie with the runner-up (D / weight)

Findings:
  WM001 warning top two options within 5% of the maximum score: a close call; decide on evidence for the key criteria
  WM002 warning another option ties the winner if one criterion's weight moves by 25% or less of its value (fragile ranking)
  WM003 info    criterion gives every option the same score (does not discriminate; consider dropping it)
  WM004 info    option eliminated by a knock-out criterion

Usage:
    python weighted_matrix.py options.csv
    python weighted_matrix.py options.csv --scale 10 --json

Exit codes: 0 no warnings, 1 warnings, 2 bad input.
"""

import argparse
import csv
import json
import re
import sys


def load(path, scale):
    with open(path, encoding="utf-8", newline="") as f:
        rows = [r for r in csv.reader(f) if r and any(c.strip() for c in r) and not r[0].lstrip().startswith("#")]
    if len(rows) < 2 or len(rows[0]) < 4:
        raise ValueError("need a header 'criterion,weight,Option A,Option B[,...]' and at least one criterion row")
    options = [c.strip() for c in rows[0][2:]]
    if len(set(options)) != len(options) or not all(options):
        raise ValueError("option names must be unique and non-empty")
    criteria = []
    for n, r in enumerate(rows[1:], 2):
        if len(r) != len(rows[0]):
            raise ValueError(f"row {n}: expected {len(rows[0])} columns, got {len(r)}")
        name, w = r[0].strip(), r[1].strip()
        try:
            scores = [float(x) for x in r[2:]]
        except ValueError:
            raise ValueError(f"row {n}: scores must be numbers")
        if any(s < 0 or s > scale for s in scores):
            raise ValueError(f"row {n}: scores must be between 0 and {scale:g}")
        m = re.fullmatch(r"must\s*>=\s*([\d.]+)", w, re.I)
        if m:
            criteria.append({"name": name, "must": float(m.group(1)), "weight": 0.0, "scores": dict(zip(options, scores))})
            continue
        try:
            weight = float(w)
        except ValueError:
            raise ValueError(f"row {n}: weight must be a number or 'must>=N'")
        if weight < 0:
            raise ValueError(f"row {n}: weight must be >= 0")
        criteria.append({"name": name, "must": None, "weight": weight, "scores": dict(zip(options, scores))})
    if not any(c["must"] is None and c["weight"] > 0 for c in criteria):
        raise ValueError("at least one weighted criterion with weight > 0 is required")
    return options, criteria


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("csv")
    ap.add_argument("--scale", type=float, default=5, help="maximum score (default 5)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        options, criteria = load(a.csv, a.scale)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    findings = []
    eliminated = {}
    for c in criteria:
        if c["must"] is not None:
            for o in options:
                if c["scores"][o] < c["must"] and o not in eliminated:
                    eliminated[o] = c["name"]
                    findings.append(("WM004", "info", f"{o} eliminated: scores {c['scores'][o]:g} on knock-out '{c['name']}' (needs >= {c['must']:g})"))
    alive = [o for o in options if o not in eliminated]
    weighted = [c for c in criteria if c["must"] is None]
    max_total = sum(c["weight"] for c in weighted) * a.scale
    totals = {o: sum(c["weight"] * c["scores"][o] for c in weighted) for o in options}
    ranking = sorted(alive, key=lambda o: -totals[o])

    for c in weighted:
        vals = {c["scores"][o] for o in alive}
        if len(alive) > 1 and len(vals) == 1:
            findings.append(("WM003", "info", f"'{c['name']}' scores every remaining option {vals.pop():g}: it does not discriminate"))

    sens = []
    if len(ranking) >= 2:
        w0, r0 = ranking[0], ranking[1]
        gap = (totals[w0] - totals[r0]) / max_total
        if gap < 0.05:
            findings.append(("WM001", "warning", f"{w0} leads {r0} by {gap:.1%} of the maximum score: a close call"))
        for c in weighted:
            best = None
            for ch in ranking[1:]:
                d = totals[w0] - totals[ch]
                diff = c["scores"][w0] - c["scores"][ch]
                if diff == 0:
                    continue
                new_w = c["weight"] - d / diff
                if new_w < 0:
                    continue
                change = new_w - c["weight"]
                if best is None or abs(change) < abs(best["change"]):
                    best = {"criterion": c["name"], "challenger": ch, "weight": c["weight"], "new_weight": new_w, "change": change}
            score_drop = (totals[w0] - totals[r0]) / c["weight"] if c["weight"] else None
            entry = {"criterion": c["name"], "weight_flip": best,
                     "winner_score_drop_to_tie": score_drop if score_drop is not None and score_drop <= c["scores"][w0] else None}
            sens.append(entry)
            if best and c["weight"] and abs(best["change"]) <= 0.25 * c["weight"]:
                findings.append(("WM002", "warning", f"{best['challenger']} ties if '{c['name']}' weight moves from {c['weight']:g} "
                                                     f"to {best['new_weight']:.2f} ({best['change'] / c['weight']:+.0%})"))

    warnings = sum(f[1] == "warning" for f in findings)
    if a.json:
        print(json.dumps({"options": [{"option": o, "total": totals[o], "percent": totals[o] / max_total * 100,
                                       "eliminated_by": eliminated.get(o)} for o in options],
                          "ranking": ranking, "sensitivity": sens,
                          "findings": [{"code": c, "severity": s, "message": m} for c, s, m in findings]}, indent=2))
        return 1 if warnings else 0

    w = max(len("criterion"), *(len(c["name"]) for c in criteria))
    cols = [max(len(o), 6) for o in options]
    print(f"{'criterion':<{w}}  {'weight':>8}  " + "  ".join(f"{o:>{cw}}" for o, cw in zip(options, cols)))
    for c in criteria:
        wt = f"must>={c['must']:g}" if c["must"] is not None else f"{c['weight']:g}"
        print(f"{c['name']:<{w}}  {wt:>8}  " + "  ".join(f"{c['scores'][o]:>{cw}g}" for o, cw in zip(options, cols)))
    print(f"{'weighted total':<{w}}  {'':>8}  " + "  ".join(
        f"{'out' if o in eliminated else f'{totals[o] / max_total:.0%}':>{cw}}" for o, cw in zip(options, cols)))
    print("\nRanking: " + " > ".join(f"{o} ({totals[o]:g}/{max_total:g})" for o in ranking))
    if sens:
        print(f"\nSensitivity (what would make {ranking[0]} lose):")
        for s in sens:
            parts = []
            if s["weight_flip"]:
                b = s["weight_flip"]
                parts.append(f"weight {b['weight']:g} -> {b['new_weight']:.2f} lets {b['challenger']} tie")
            else:
                parts.append("no weight change flips the winner")
            if s["winner_score_drop_to_tie"] is not None:
                parts.append(f"{ranking[0]} score -{s['winner_score_drop_to_tie']:.2f} ties {ranking[1]}")
            print(f"  {s['criterion']:<{w}}  " + "; ".join(parts))
    if findings:
        print()
    for c, s, m in findings:
        print(f"{c} [{s}] {m}")
    return 1 if warnings else 0


if __name__ == "__main__":
    sys.exit(main())
