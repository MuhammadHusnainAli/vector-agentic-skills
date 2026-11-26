#!/usr/bin/env python3
"""Queueing model of a request path: per-stage utilisation, waiting, the bottleneck, and where latency blows up.

Each stage is NAME:SERVICE_MS:SERVERS[:VISITS] (VISITS = calls per request, default 1), modelled as a G/G/c queue:
  utilisation   rho = rate x visits x service / servers
  P(wait)       Erlang C(c, a) computed with the stable Erlang B recursion
  mean wait     Wq = C / (c*mu - lambda) x (ca^2 + cs^2) / 2        (Allen-Cunneen correction for non-Poisson traffic)
  wait pXX      ln(C / (1 - p)) / (c*mu - lambda) x (ca^2 + cs^2) / 2  (exponential-tail approximation; 0 when C < 1 - p)
End-to-end mean = sum over stages of visits x (Wq + service). The end-to-end p99 adds per-stage p99s, an upper bound.

Findings:
  QM001 error   stage saturated (rho >= 1): queues grow without bound
  QM002 warning stage above --max-util (default 0.8): latency rises steeply with small load increases
  QM003 warning --target-ms exceeded by the end-to-end mean or p99 at the given rate
  QM004 info    bottleneck stage, maximum throughput and headroom

Usage:
    python queue_model.py --rate 800 --stage api:20:32 --stage db:4:8:3 --stage cache:0.5:4:2 --target-ms 100
    python queue_model.py --rate 50 --stage worker:150:10 --cv-service 2 --json

Exit codes: 0 no errors or warnings, 1 errors or warnings, 2 bad arguments.
"""

import argparse
import json
import math
import sys


def erlang_c(c, a):
    """Probability an arrival waits in M/M/c with offered load a (= lambda/mu); requires a < c."""
    b = 1.0
    for k in range(1, c + 1):
        b = a * b / (k + a * b)
    rho = a / c
    return b / (1 - rho * (1 - b))


def stage_metrics(rate, st, scv, pct):
    lam = rate * st["visits"]
    s = st["service_ms"] / 1000
    c = st["servers"]
    a = lam * s
    rho = a / c
    if rho >= 1:
        return {"rho": rho, "saturated": True}
    pw = erlang_c(c, a) if lam > 0 else 0.0
    gap = c / s - lam
    wq = pw / gap * scv
    wq_p = (math.log(pw / (1 - pct)) / gap * scv) if pw > 1 - pct else 0.0
    return {"rho": rho, "saturated": False, "p_wait": pw, "wq_ms": wq * 1000, "wq_p_ms": wq_p * 1000,
            "resp_ms": st["visits"] * (wq + s) * 1000, "resp_p_ms": st["visits"] * (wq_p + s) * 1000}


def path(rate, stages, scv, pct):
    ms = [stage_metrics(rate, st, scv, pct) for st in stages]
    if any(m["saturated"] for m in ms):
        return ms, math.inf, math.inf
    return ms, sum(m["resp_ms"] for m in ms), sum(m["resp_p_ms"] for m in ms)


def parse_stage(text):
    parts = text.split(":")
    if len(parts) not in (3, 4):
        raise argparse.ArgumentTypeError(f"{text!r}: expected NAME:SERVICE_MS:SERVERS[:VISITS]")
    try:
        st = {"name": parts[0], "service_ms": float(parts[1]), "servers": int(parts[2]), "visits": float(parts[3]) if len(parts) == 4 else 1.0}
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r}: SERVICE_MS and VISITS must be numbers, SERVERS an integer")
    if not st["name"] or st["service_ms"] <= 0 or st["servers"] < 1 or st["visits"] <= 0:
        raise argparse.ArgumentTypeError(f"{text!r}: service and visits must be > 0, servers >= 1")
    return st


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rate", type=float, required=True, help="requests per second entering the path")
    ap.add_argument("--stage", type=parse_stage, action="append", required=True, help="NAME:SERVICE_MS:SERVERS[:VISITS]")
    ap.add_argument("--cv-arrival", type=float, default=1.0, help="coefficient of variation of inter-arrival times (1 = Poisson)")
    ap.add_argument("--cv-service", type=float, default=1.0, help="coefficient of variation of service times (1 = exponential)")
    ap.add_argument("--percentile", type=float, default=99, help="latency percentile to report (default 99)")
    ap.add_argument("--target-ms", type=float, help="latency target for the end-to-end percentile")
    ap.add_argument("--max-util", type=float, default=0.8)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.rate <= 0 or not 50 <= a.percentile < 100 or a.cv_arrival < 0 or a.cv_service < 0:
        print("error: --rate must be > 0, --percentile in [50, 100), CVs >= 0", file=sys.stderr)
        return 2
    scv = (a.cv_arrival ** 2 + a.cv_service ** 2) / 2
    pct = a.percentile / 100
    stages = a.stage
    tag = f"p{a.percentile:g}"

    ms, mean, tail = path(a.rate, stages, scv, pct)
    caps = [st["servers"] / (st["service_ms"] / 1000 * st["visits"]) for st in stages]
    max_rate = min(caps)
    bottleneck = stages[caps.index(max_rate)]["name"]

    def max_rate_for(target):
        lo, hi = 0.0, max_rate
        for _ in range(60):
            mid = (lo + hi) / 2
            if path(mid, stages, scv, pct)[2] <= target:
                lo = mid
            else:
                hi = mid
        return lo

    target_rate = max_rate_for(a.target_ms) if a.target_ms else None
    findings = []
    for st, m in zip(stages, ms):
        if m["saturated"]:
            load = a.rate * st["visits"] * st["service_ms"] / 1000
            findings.append(("QM001", "error", f"{st['name']} saturated: utilisation {m['rho']:.2f}; needs >= {math.floor(load) + 1} servers to be stable, "
                                               f"{math.ceil(load / a.max_util)} for {a.max_util:.0%} utilisation"))
        elif m["rho"] > a.max_util:
            findings.append(("QM002", "warning", f"{st['name']} at {m['rho']:.0%} utilisation (above {a.max_util:.0%})"))
    if a.target_ms and tail > a.target_ms:
        got = "unbounded (a stage is saturated)" if math.isinf(tail) else f"{tail:,.1f} ms"
        findings.append(("QM003", "warning", f"end-to-end {tag} {got} misses the {a.target_ms:g} ms target"))
    findings.append(("QM004", "info", f"bottleneck {bottleneck}: max {max_rate:,.0f} req/s ({max_rate / a.rate:.2f}x current)"
                     + (f"; {tag} <= {a.target_ms:g} ms up to {target_rate:,.0f} req/s" if target_rate is not None else "")))

    sweep = []
    for f in (0.5, 0.7, 0.8, 0.9, 0.95):
        _, m_, t_ = path(max_rate * f, stages, scv, pct)
        sweep.append({"load": f, "rate": max_rate * f, "mean_ms": m_, "tail_ms": t_})

    errors = sum(f[1] == "error" for f in findings)
    warnings = sum(f[1] == "warning" for f in findings)
    if a.json:
        out = {"rate": a.rate, "percentile": a.percentile, "stages": [], "mean_ms": None if math.isinf(mean) else mean,
               "tail_ms": None if math.isinf(tail) else tail, "bottleneck": bottleneck, "max_rate": max_rate,
               "max_rate_for_target": target_rate, "sweep": sweep,
               "findings": [{"code": c, "severity": s, "message": m} for c, s, m in findings]}
        for st, m in zip(stages, ms):
            out["stages"].append({**st, **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()}})
        print(json.dumps(out, indent=2, default=lambda x: None))
    else:
        w = max(5, *(len(st["name"]) for st in stages))
        print(f"{'stage':<{w}}  visits  service  servers   util  P(wait)  wait mean  wait {tag:<4}  per request")
        for st, m in zip(stages, ms):
            if m["saturated"]:
                print(f"{st['name']:<{w}}  {st['visits']:>6g}  {st['service_ms']:>5g} ms  {st['servers']:>7}  {m['rho']:>5.2f}  SATURATED")
            else:
                print(f"{st['name']:<{w}}  {st['visits']:>6g}  {st['service_ms']:>5g} ms  {st['servers']:>7}  {m['rho']:>5.2f}  {m['p_wait']:>7.3f}"
                      f"  {m['wq_ms']:>6.2f} ms  {m['wq_p_ms']:>6.2f} ms  {m['resp_ms']:>8.2f} ms")
        if math.isinf(mean):
            print(f"\nEnd to end at {a.rate:,.0f} req/s: saturated")
        else:
            print(f"\nEnd to end at {a.rate:,.0f} req/s: mean {mean:,.1f} ms, {tag} <= {tail:,.1f} ms (sum of stage {tag}s)")
        print("\nLoad sweep (share of max throughput):")
        for r in sweep:
            print(f"  {r['load']:>4.0%}  {r['rate']:>10,.0f} req/s  mean {r['mean_ms']:>8,.1f} ms  {tag} {r['tail_ms']:>8,.1f} ms")
        print()
        for c, s, m in findings:
            print(f"{c} [{s}] {m}")
    return 1 if errors or warnings else 0


if __name__ == "__main__":
    sys.exit(main())
