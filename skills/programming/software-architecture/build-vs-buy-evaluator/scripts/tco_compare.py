#!/usr/bin/env python3
"""Multi-year total cost of ownership for build vs buy (or any options), with discounting, crossover and sensitivity.

Each --option is "NAME: key=value ..." with keys (amounts accept k/M suffixes, rates accept %):
  upfront=     one-time cost at the start (build effort, implementation, migration, onboarding)
  annual=      yearly fixed cost (maintenance team share, subscription base, hosting)
  escalator=   yearly increase of the annual cost (price rises, salary inflation)
  per-unit=    usage price per unit per year (seat, 1k API calls, GB...)
  units=       units in year 1;   unit-growth= yearly growth of units
  delay=       months until the option delivers value (cost of delay = delay x --value-per-month, booked in year 1)
  exit=        one-time cost to leave the option at the end of the horizon (data migration, rewrite)

Costs for year t are discounted by (1 + rate)^t, upfront at t = 0. Reported: cost per year, nominal and discounted totals
(NPV of costs), ranking, the year cumulative costs cross, and how much each cost component of the cheapest option would
have to grow for the runner-up to tie.

Findings:
  TC001 warning cheapest and runner-up within 10% (decide on risk, strategy and capability, not cost)
  TC002 warning cheapest option loses if one of its cost components is 30% or less higher (fragile)
  TC003 info    upfront-heavy option with annual cost under 15% of upfront: check maintenance (often 15-25% a year)
  TC004 info    usage cost grows more than 3x over the horizon: negotiate tiers or caps

Usage:
    python tco_compare.py --years 5 --discount 8% \
      --option "build: upfront=600k annual=180k escalator=4% delay=9" \
      --option "buy: upfront=80k annual=60k per-unit=12 units=2000 unit-growth=25% escalator=7% exit=150k" \
      --value-per-month 40k

Exit codes: 0 no warnings, 1 warnings, 2 bad arguments.
"""

import argparse
import json
import re
import sys

SUFFIX = {"": 1, "k": 1e3, "m": 1e6, "b": 1e9}
KEYS = {"upfront", "annual", "escalator", "per-unit", "units", "unit-growth", "delay", "exit"}
RATES = {"escalator", "unit-growth"}


def number(text, rate=False):
    t = text.strip().lower()
    if t.endswith("%"):
        return float(t[:-1]) / 100
    m = re.fullmatch(r"([\d.]+)\s*([kmb]?)", t)
    if not m:
        raise ValueError(f"{text!r} is not a number")
    v = float(m.group(1)) * SUFFIX[m.group(2)]
    return v / 100 if rate and v >= 1 else v


def option(text):
    name, sep, rest = text.partition(":")
    if not sep or not name.strip():
        raise argparse.ArgumentTypeError(f"{text!r}: expected 'NAME: key=value ...'")
    spec = {k: 0.0 for k in KEYS}
    for tok in rest.split():
        k, eq, v = tok.partition("=")
        if not eq or k not in KEYS:
            raise argparse.ArgumentTypeError(f"{tok!r}: unknown key (use {', '.join(sorted(KEYS))})")
        try:
            spec[k] = number(v, rate=k in RATES)
        except ValueError as e:
            raise argparse.ArgumentTypeError(str(e))
        if spec[k] < 0:
            raise argparse.ArgumentTypeError(f"{tok!r}: must be >= 0")
    spec["name"] = name.strip()
    return spec


def streams(o, years, value_per_month):
    """Cost per component per year index 0..years (0 = upfront)."""
    comp = {"upfront": [0.0] * (years + 1), "annual": [0.0] * (years + 1), "usage": [0.0] * (years + 1),
            "delay": [0.0] * (years + 1), "exit": [0.0] * (years + 1)}
    comp["upfront"][0] = o["upfront"]
    for t in range(1, years + 1):
        comp["annual"][t] = o["annual"] * (1 + o["escalator"]) ** (t - 1)
        comp["usage"][t] = o["per-unit"] * o["units"] * (1 + o["unit-growth"]) ** (t - 1) * (1 + o["escalator"]) ** (t - 1)
    comp["delay"][1] = o["delay"] * value_per_month
    comp["exit"][years] = o["exit"]
    return comp


def npv(series, rate):
    return sum(v / (1 + rate) ** t for t, v in enumerate(series))


def money(v):
    return f"{v:,.0f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--option", type=option, action="append", required=True, help='"NAME: upfront=.. annual=.. ..."')
    ap.add_argument("--years", type=int, default=5)
    ap.add_argument("--discount", default="8%", help="annual discount rate (default 8%%)")
    ap.add_argument("--value-per-month", default="0", help="business value per month, for cost of delay")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        rate = number(a.discount, rate=True)
        vpm = number(a.value_per_month)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if len(a.option) < 2 or not 1 <= a.years <= 30 or rate >= 1:
        print("error: give at least two --option, --years 1..30, --discount below 100%", file=sys.stderr)
        return 2
    if len({o["name"] for o in a.option}) != len(a.option):
        print("error: option names must be unique", file=sys.stderr)
        return 2

    res = {}
    for o in a.option:
        comp = streams(o, a.years, vpm)
        per_year = [sum(c[t] for c in comp.values()) for t in range(a.years + 1)]
        res[o["name"]] = {"spec": o, "components": comp, "per_year": per_year, "nominal": sum(per_year),
                          "npv": npv(per_year, rate), "component_npv": {k: npv(v, rate) for k, v in comp.items()}}
    ranking = sorted(res, key=lambda n: res[n]["npv"])
    best, second = ranking[0], ranking[1]

    cross = None
    cb = cs = 0.0
    for t in range(a.years + 1):
        cb += res[best]["per_year"][t]
        cs += res[second]["per_year"][t]
        if cb <= cs and cross is None:
            cross = t
        elif cb > cs:
            cross = None
    findings = []
    gap = res[second]["npv"] - res[best]["npv"]
    if gap < 0.10 * res[best]["npv"]:
        findings.append(("TC001", "warning", f"{best} is only {gap / res[best]['npv']:.1%} cheaper than {second} (NPV): decide on non-cost factors"))
    flips = {}
    for k, v in res[best]["component_npv"].items():
        if v > 0:
            flips[k] = gap / v
            if flips[k] <= 0.30:
                findings.append(("TC002", "warning", f"{second} ties if {best}'s {k} cost is {flips[k]:.0%} higher"))
    for n, r in res.items():
        o = r["spec"]
        if o["upfront"] > 0 and o["annual"] < 0.15 * o["upfront"]:
            findings.append(("TC003", "info", f"{n}: annual cost {money(o['annual'])} is under 15% of upfront {money(o['upfront'])}: is maintenance included?"))
        u = r["components"]["usage"]
        if u[1] > 0 and u[a.years] > 3 * u[1]:
            findings.append(("TC004", "info", f"{n}: usage cost grows {u[a.years] / u[1]:.1f}x by year {a.years}: negotiate tiers or caps"))

    warnings = sum(f[1] == "warning" for f in findings)
    if a.json:
        print(json.dumps({"years": a.years, "discount_rate": rate,
                          "options": {n: {"per_year": r["per_year"], "nominal": r["nominal"], "npv": r["npv"],
                                          "component_npv": r["component_npv"]} for n, r in res.items()},
                          "ranking": ranking, "crossover_year": cross, "flip_increase": flips,
                          "findings": [{"code": c, "severity": s, "message": m} for c, s, m in findings]}, indent=2))
        return 1 if warnings else 0

    w = max(6, *(len(n) for n in res))
    print(f"Costs per year ({a.years} years, discount {rate:.1%}" + (f", value {money(vpm)}/month for cost of delay" if vpm else "") + ")")
    print(f"{'option':<{w}}  " + "  ".join(f"{'Y' + str(t):>10}" for t in range(a.years + 1)) + f"  {'nominal':>12}  {'NPV':>12}")
    for n in ranking:
        r = res[n]
        print(f"{n:<{w}}  " + "  ".join(f"{money(v):>10}" for v in r["per_year"]) + f"  {money(r['nominal']):>12}  {money(r['npv']):>12}")
    print(f"\nCheapest: {best}, NPV {money(gap)} ({gap / res[second]['npv']:.1%}) below {second}")
    if cross is not None and cross > 0:
        print(f"Cumulative costs: {best} becomes cheaper than {second} from year {cross} on")
    elif cross == 0:
        print(f"Cumulative costs: {best} is cheaper than {second} in every year")
    print(f"What would make {best} lose (increase in one of its cost components):")
    for k, f in flips.items():
        print(f"  {k:<8} +{f:.0%}")
    if findings:
        print()
    for c, s, m in findings:
        print(f"{c} [{s}] {m}")
    return 1 if warnings else 0


if __name__ == "__main__":
    sys.exit(main())
