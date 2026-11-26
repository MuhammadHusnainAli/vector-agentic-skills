#!/usr/bin/env python3
"""Simulate a retry policy: delay schedule, time to give up, deadline fit, and load amplification during failures.

Strategies (AWS Architecture Blog naming):
  constant       base every time
  exponential    min(cap, base x 2^attempt)                       (no jitter: retries synchronise)
  full           random(0, min(cap, base x 2^attempt))            (recommended default)
  equal          half fixed + half random of the exponential delay
  decorrelated   min(cap, random(base, previous x 3))

Amplification:
  one layer with failure probability p and n attempts sends 1 + p + p^2 + ... + p^(n-1) requests per call
  stacked layers multiply: 3 layers x 3 attempts at p=1 (full outage) = 27 requests to the bottom service
  a retry budget caps retries at --budget x first attempts (e.g. 0.1 = at most 10% extra)

Warnings:
  RB001 worst-case amplification above --max-amplification across layers
  RB002 time until the last attempt (p99 with jitter) exceeds --deadline-ms
  RB003 no jitter: clients retry in lockstep (thundering herd)
  RB004 more than 5 attempts per layer without a retry budget
  RB005 cap above 60 s or missing for exponential strategies

Usage:
    python retry_sim.py --strategy full --base-ms 100 --cap-ms 5000 --attempts 4 --deadline-ms 10000
    python retry_sim.py --strategy exponential --attempts 5 --layers 3,3,5 --failure-rate 1 --json

Exit codes: 0 policy fine, 1 warnings, 2 bad arguments.
"""

import argparse
import json
import random
import statistics
import sys


def delays(strategy, base, cap, attempts, rng):
    out, prev = [], base
    for i in range(attempts - 1):                    # delays between attempts
        exp = min(cap, base * 2 ** i)
        if strategy == "constant":
            d = base
        elif strategy == "exponential":
            d = exp
        elif strategy == "full":
            d = rng.uniform(0, exp)
        elif strategy == "equal":
            d = exp / 2 + rng.uniform(0, exp / 2)
        else:                                        # decorrelated
            d = min(cap, rng.uniform(base, prev * 3))
            prev = d
        out.append(d)
    return out


def amplification(layers, p):
    total = 1.0
    for n in layers:
        total *= sum(p ** k for k in range(n))
    return total


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--strategy", choices=["constant", "exponential", "full", "equal", "decorrelated"], default="full")
    ap.add_argument("--base-ms", type=float, default=100)
    ap.add_argument("--cap-ms", type=float, default=10000)
    ap.add_argument("--attempts", type=int, default=4, help="total attempts including the first (default 4)")
    ap.add_argument("--timeout-ms", type=float, default=1000, help="per-attempt timeout (default 1000)")
    ap.add_argument("--deadline-ms", type=float, default=30000, help="caller's overall deadline (default 30000)")
    ap.add_argument("--layers", default="", help="attempts per layer below this one, e.g. 3,3 (this layer is added first)")
    ap.add_argument("--failure-rate", type=float, default=1.0, help="probability an attempt fails (default 1.0 = outage)")
    ap.add_argument("--budget", type=float, help="retry budget as a fraction of first attempts (e.g. 0.1)")
    ap.add_argument("--max-amplification", type=float, default=10)
    ap.add_argument("--samples", type=int, default=2000, help="jitter samples for percentiles (default 2000)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        layers = [a.attempts] + [int(x) for x in a.layers.split(",") if x.strip()]
    except ValueError:
        print("error: --layers must be comma-separated integers", file=sys.stderr)
        return 2
    if a.attempts < 1 or any(n < 1 for n in layers) or not 0 <= a.failure_rate <= 1 or a.base_ms <= 0 or a.cap_ms <= 0:
        print("error: attempts >= 1, 0 <= failure-rate <= 1, base and cap > 0", file=sys.stderr)
        return 2

    rng = random.Random(a.seed)
    example = delays(a.strategy, a.base_ms, a.cap_ms, a.attempts, rng)
    totals = []
    for _ in range(a.samples):
        d = delays(a.strategy, a.base_ms, a.cap_ms, a.attempts, rng)
        totals.append(sum(d) + a.timeout_ms * a.attempts)       # worst case: every attempt times out
    totals.sort()
    p50 = statistics.median(totals)
    p99 = totals[min(len(totals) - 1, int(len(totals) * 0.99))]
    amp = amplification(layers, a.failure_rate)
    warn = []
    eff = amplification(layers, a.failure_rate) if a.budget is None else (1 + a.budget) ** len(layers)
    if eff > a.max_amplification:
        warn.append(("RB001", f"{eff:,.1f}x requests reach the bottom layer during failures ({' x '.join(map(str, layers))} attempts): "
                              "retry at one layer only, or add retry budgets"))
    if p99 > a.deadline_ms:
        warn.append(("RB002", f"p99 time to exhaust retries {p99:,.0f} ms exceeds the {a.deadline_ms:,.0f} ms deadline: fewer attempts or shorter timeouts"))
    if a.strategy in ("constant", "exponential"):
        warn.append(("RB003", f"'{a.strategy}' has no jitter: synchronised clients retry together; use full or decorrelated jitter"))
    if a.attempts > 5 and a.budget is None:
        warn.append(("RB004", f"{a.attempts} attempts without a retry budget"))
    if a.strategy != "constant" and a.cap_ms > 60000:
        warn.append(("RB005", f"cap {a.cap_ms:,.0f} ms: backoff can grow past a minute; cap it (e.g. 5-30 s)"))

    rows = [
        ("Strategy", f"{a.strategy} (base {a.base_ms:g} ms, cap {a.cap_ms:g} ms, {a.attempts} attempts)"),
        ("Example delays", ", ".join(f"{d:,.0f} ms" for d in example) or "none"),
        ("Time to give up", f"p50 {p50:,.0f} ms, p99 {p99:,.0f} ms (with {a.timeout_ms:g} ms timeouts)"),
        ("Requests per call during failures", f"{amplification([a.attempts], a.failure_rate):,.2f} at this layer"),
        ("Amplification across layers", f"{amp:,.1f}x ({' x '.join(map(str, layers))} attempts, failure rate {a.failure_rate:g})"),
    ]
    if a.budget is not None:
        rows.append(("With retry budget", f"at most {(1 + a.budget) ** len(layers):,.2f}x across {len(layers)} layer(s) ({a.budget:.0%} per layer)"))
    if a.json:
        print(json.dumps({"example_delays_ms": example, "give_up_p50_ms": p50, "give_up_p99_ms": p99,
                          "amplification": amp, "effective_amplification": eff,
                          "warnings": [{"code": c, "message": m} for c, m in warn]}, indent=2))
    else:
        w = max(len(k) for k, _ in rows)
        for k, v in rows:
            print(f"{k:<{w}}  {v}")
        if warn:
            print()
        for c, m in warn:
            print(f"{c} [warn] {m}")
    return 1 if warn else 0


if __name__ == "__main__":
    sys.exit(main())
