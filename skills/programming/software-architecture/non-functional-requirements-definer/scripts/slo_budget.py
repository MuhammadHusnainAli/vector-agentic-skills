#!/usr/bin/env python3
"""Availability and SLO arithmetic: nines to downtime, error budgets, composite availability and burn-rate alerts.

  downtime budget     = (1 - SLO) x period                    bad-request budget = (1 - SLO) x requests in the period
  serial dependencies = product of availabilities             (every part must be up)
  redundant replicas  = 1 - (1 - a)^n                         (--part NAME=99.9x3: any of 3 replicas suffices,
                                                               assuming independent failures)
  burn rate           = observed error rate / (1 - SLO)       (1.0 spends the budget exactly over the period)
  alert thresholds    = multiwindow, multi-burn-rate (Google SRE workbook): page on 2% of the budget in 1 h or 5% in 6 h,
                        ticket on 10% in 3 days; threshold burn = budget share x period hours / window hours

Findings:
  SB001 warning composite availability of --part dependencies is below --slo (the target is unreachable as designed)
  SB002 warning error budget for the period already spent (--bad/--total, or --consumed)
  SB003 warning current burn rate would exhaust the budget before the period ends
  SB004 info    SLO of 99.99% or more: under 5 minutes a month; requires automated detection and recovery

Usage:
    python slo_budget.py --slo 99.95
    python slo_budget.py --slo 99.9 --period 28d --requests 120M
    python slo_budget.py --slo 99.95 --part lb=99.99 --part api=99.95x3 --part db=99.95 --part psp=99.9
    python slo_budget.py --slo 99.9 --bad 52000 --total 40M --elapsed 12d --json

Exit codes: 0 no warnings, 1 warnings, 2 bad arguments.
"""

import argparse
import json
import re
import sys

UNITS = {"m": 60, "h": 3600, "d": 86400, "w": 604800}
SUFFIX = {"": 1, "k": 1e3, "m": 1e6, "b": 1e9, "g": 1e9}


def duration(text):
    m = re.fullmatch(r"\s*([\d.]+)\s*([mhdw])\s*", text)
    if not m:
        raise argparse.ArgumentTypeError(f"{text!r}: expected a duration like 30d, 28d, 4w, 12h")
    return float(m.group(1)) * UNITS[m.group(2)]


def count(text):
    m = re.fullmatch(r"\s*([\d.]+)\s*([kKmMbBgG]?)\s*", text)
    if not m:
        raise argparse.ArgumentTypeError(f"{text!r}: expected a number with optional k/M/B suffix")
    return float(m.group(1)) * SUFFIX[m.group(2).lower()]


def percent(text):
    v = float(text.rstrip("%"))
    if not 0 < v < 100:
        raise argparse.ArgumentTypeError("availability must be between 0 and 100 (exclusive)")
    return v


def part(text):
    m = re.fullmatch(r"\s*([\w.-]+)\s*=\s*([\d.]+)%?(?:\s*x\s*(\d+))?\s*", text)
    if not m:
        raise argparse.ArgumentTypeError(f"{text!r}: expected NAME=AVAILABILITY[xREPLICAS], e.g. api=99.95x3")
    a = percent(m.group(2))
    return {"name": m.group(1), "availability": a, "replicas": int(m.group(3) or 1)}


def human(seconds):
    if seconds >= 86400:
        return f"{seconds / 86400:,.2f} d"
    if seconds >= 3600:
        return f"{seconds / 3600:,.2f} h"
    if seconds >= 60:
        return f"{seconds / 60:,.1f} min"
    return f"{seconds:,.1f} s"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--slo", type=percent, required=True, help="target availability in percent, e.g. 99.95")
    ap.add_argument("--period", type=duration, default=duration("30d"), help="SLO window (default 30d)")
    ap.add_argument("--requests", type=count, help="requests per period, for a request-based budget")
    ap.add_argument("--part", type=part, action="append", default=[], help="serial dependency NAME=AVAIL[xREPLICAS] (repeatable)")
    ap.add_argument("--bad", type=count, help="bad events so far in the period")
    ap.add_argument("--total", type=count, help="total events so far in the period")
    ap.add_argument("--consumed", type=float, help="share of the error budget already spent, in percent")
    ap.add_argument("--elapsed", type=duration, help="time elapsed in the period (for burn rate projection)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if (a.bad is None) != (a.total is None) or (a.total is not None and (a.total <= 0 or a.bad > a.total)):
        print("error: give --bad and --total together, with 0 <= bad <= total and total > 0", file=sys.stderr)
        return 2
    if a.elapsed is not None and a.elapsed > a.period:
        print("error: --elapsed cannot exceed --period", file=sys.stderr)
        return 2

    err = 1 - a.slo / 100
    p_hours = a.period / 3600
    out = {"slo": a.slo, "period_days": a.period / 86400, "error_budget_ratio": err,
           "downtime_per_period_s": err * a.period, "downtime_per_day_s": err * 86400,
           "downtime_per_week_s": err * 604800, "downtime_per_year_s": err * 365 * 86400}
    if a.requests:
        out["bad_requests_allowed"] = err * a.requests
    alerts = []
    for name, share, window_h, short_h in (("page", 0.02, 1, 5 / 60), ("page", 0.05, 6, 0.5), ("ticket", 0.10, 72, 6)):
        burn = share * p_hours / window_h
        alerts.append({"severity": name, "budget_share": share, "long_window_h": window_h, "short_window_h": short_h,
                       "burn_rate": burn, "error_rate": burn * err})
    out["alerts"] = alerts

    findings = []
    if a.part:
        rows, total = [], 1.0
        for p in a.part:
            single = p["availability"] / 100
            eff = 1 - (1 - single) ** p["replicas"]
            total *= eff
            rows.append({**p, "effective": eff * 100})
        out["parts"], out["composite"] = rows, total * 100
        if total * 100 < a.slo:
            findings.append(("SB001", "warning", f"dependencies allow at most {total * 100:.4f}% < SLO {a.slo:g}%: "
                                                 f"{human((1 - total) * a.period)} expected downtime per period vs budget {human(err * a.period)}"))

    consumed = None
    if a.total is not None:
        consumed = (a.bad / a.total) / err * 100 if err else 0
        out["observed_error_rate"] = a.bad / a.total
    elif a.consumed is not None:
        consumed = a.consumed
    if consumed is not None:
        out["budget_consumed_pct"] = consumed
        if consumed >= 100:
            findings.append(("SB002", "warning", f"{consumed:,.0f}% of the error budget spent: freeze risky changes, prioritise reliability"))
        if a.elapsed:
            share_time = a.elapsed / a.period
            burn = (consumed / 100) / share_time
            out["burn_rate"] = burn
            if burn > 1 and consumed < 100:
                left = (1 - consumed / 100) * a.elapsed / (consumed / 100)     # remaining budget at the current pace
                findings.append(("SB003", "warning", f"burn rate {burn:.2f}: budget runs out in {human(left)}, "
                                                     f"before the period ends in {human(a.period - a.elapsed)}"))
    if a.slo >= 99.99:
        findings.append(("SB004", "info", f"{a.slo:g}% allows {human(err * a.period)} per {a.period / 86400:g} days: "
                                          "only automated detection and failover can stay inside it"))

    warnings = sum(f[1] == "warning" for f in findings)
    if a.json:
        out["findings"] = [{"code": c, "severity": s, "message": m} for c, s, m in findings]
        print(json.dumps(out, indent=2))
        return 1 if warnings else 0

    print(f"SLO {a.slo:g}% over {a.period / 86400:g} days: error budget {err:.4%}")
    print(f"  Downtime allowed   {human(err * a.period)} per period, {human(err * 86400)}/day, {human(err * 604800)}/week, "
          f"{human(err * 365 * 86400)}/year")
    if a.requests:
        print(f"  Bad requests       {err * a.requests:,.0f} of {a.requests:,.0f} per period")
    if a.part:
        print("\nComposite availability (serial chain):")
        for r in out["parts"]:
            rep = f" x{r['replicas']} redundant" if r["replicas"] > 1 else ""
            avail = f"{r['availability']:g}%"
            print(f"  {r['name']:<14} {avail:<8}{rep:<14} -> {r['effective']:.5f}%")
        print(f"  {'total':<14} {out['composite']:.4f}%  ({human((1 - out['composite'] / 100) * a.period)} expected downtime per period)")
    if consumed is not None:
        line = f"\nBudget consumed    {consumed:,.1f}%"
        if "observed_error_rate" in out:
            line += f" (error rate {out['observed_error_rate']:.4%})"
        if "burn_rate" in out:
            line += f", burn rate {out['burn_rate']:.2f} after {human(a.elapsed)}"
        print(line)
    print("\nBurn-rate alerts (multiwindow):")
    for al in alerts:
        print(f"  {al['severity']:<6} burn >= {al['burn_rate']:>5.1f} (error rate >= {al['error_rate']:.3%}) over {human(al['long_window_h'] * 3600)} "
              f"and {human(al['short_window_h'] * 3600)}   ({al['budget_share']:.0%} of budget)")
    if findings:
        print()
    for c, s, m in findings:
        print(f"{c} [{s}] {m}")
    return 1 if warnings else 0


if __name__ == "__main__":
    sys.exit(main())
