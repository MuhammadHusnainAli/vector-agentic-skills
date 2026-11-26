#!/usr/bin/env python3
"""Run rate-limiting algorithms against the same traffic and compare what each admits.

Policy: --limit requests per --window seconds, per key. Algorithms:
  token-bucket     refill limit/window tokens per second, capacity --capacity (default = limit). GCRA gives the same decisions.
  fixed-window     counter per aligned window [k*W, (k+1)*W)
  sliding-log      exact count of admitted requests in the last W seconds (memory grows with the limit)
  sliding-counter  previous window count x remaining overlap + current count (Cloudflare-style approximation)

Traffic: --trace FILE (one request per line: "TIMESTAMP [KEY]", seconds), or synthetic Poisson traffic
(--poisson RATE --seconds S --seed N) plus --burst COUNT@TIME (repeatable; COUNT requests spread over 100 ms at TIME).

For each algorithm: admitted, rejected, rejection rate, and the most requests admitted for one key in any sliding
W-second window. Findings:
  LS001 warning algorithm admitted more than --limit in some sliding window (e.g. fixed-window boundary bursts up to 2x)
  LS002 info    algorithms disagree on more than 5% of requests: choose deliberately

Usage:
    python limiter_sim.py --limit 100 --window 60 --trace requests.txt
    python limiter_sim.py --limit 10 --window 1 --poisson 8 --seconds 30 --burst 25@10.95 --seed 7 --json

Exit codes: 0 simulated, 2 bad arguments or unreadable trace.
"""

import argparse
import json
import math
import random
import sys
from collections import defaultdict, deque

ALGOS = ("token-bucket", "fixed-window", "sliding-log", "sliding-counter")


class TokenBucket:
    def __init__(self, limit, window, burst):
        self.rate, self.cap, self.state = limit / window, burst, {}

    def allow(self, key, t):
        tokens, last = self.state.get(key, (self.cap, t))
        tokens = min(self.cap, tokens + (t - last) * self.rate)
        ok = tokens >= 1 - 1e-9
        self.state[key] = (tokens - 1 if ok else tokens, t)
        return ok


class FixedWindow:
    def __init__(self, limit, window):
        self.limit, self.w, self.state = limit, window, {}

    def allow(self, key, t):
        win = math.floor(t / self.w)
        cur, n = self.state.get(key, (win, 0))
        if cur != win:
            cur, n = win, 0
        ok = n < self.limit
        self.state[key] = (cur, n + 1 if ok else n)
        return ok


class SlidingLog:
    def __init__(self, limit, window):
        self.limit, self.w, self.state = limit, window, defaultdict(deque)

    def allow(self, key, t):
        log = self.state[key]
        while log and log[0] <= t - self.w:
            log.popleft()
        if len(log) < self.limit:
            log.append(t)
            return True
        return False


class SlidingCounter:
    def __init__(self, limit, window):
        self.limit, self.w, self.state = limit, window, {}

    def allow(self, key, t):
        win = math.floor(t / self.w)
        cur, curn, prevn = self.state.get(key, (win, 0, 0))
        if win == cur + 1:
            prevn, curn = curn, 0
        elif win > cur + 1:
            prevn, curn = 0, 0
        elapsed = t - win * self.w
        estimate = prevn * (1 - elapsed / self.w) + curn
        ok = estimate < self.limit
        self.state[key] = (win, curn + 1 if ok else curn, prevn)
        return ok


def max_in_window(times, w):
    best, i = 0, 0
    for j, t in enumerate(times):
        while times[i] <= t - w:
            i += 1
        best = max(best, j - i + 1)
    return best


def load_trace(path):
    reqs = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            parts = line.split()
            try:
                reqs.append((float(parts[0]), parts[1] if len(parts) > 1 else "-"))
            except ValueError:
                raise ValueError(f"line {n}: expected 'TIMESTAMP [KEY]', got {line!r}")
    return reqs


def burst(text):
    try:
        count, at = text.split("@")
        count, at = int(count), float(at)
        if count < 1 or at < 0:
            raise ValueError
        return count, at
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r}: expected COUNT@TIME, e.g. 25@10.95")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--limit", type=int, required=True, help="requests allowed per window")
    ap.add_argument("--window", type=float, required=True, help="window length in seconds")
    ap.add_argument("--capacity", type=int, help="token bucket capacity (default = limit)")
    ap.add_argument("--trace", help="file with 'TIMESTAMP [KEY]' per line")
    ap.add_argument("--poisson", type=float, help="synthetic average requests per second")
    ap.add_argument("--seconds", type=float, default=60, help="synthetic duration (default 60)")
    ap.add_argument("--burst", dest="bursts", type=burst, action="append", default=[], metavar="COUNT@TIME",
                    help="add COUNT requests within 100 ms at TIME (repeatable)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.limit < 1 or a.window <= 0 or (a.capacity is not None and a.capacity < 1):
        print("error: --limit >= 1, --window > 0, --capacity >= 1", file=sys.stderr)
        return 2

    if a.trace:
        try:
            reqs = load_trace(a.trace)
        except (OSError, ValueError) as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
    elif a.poisson or a.bursts:
        rng = random.Random(a.seed)
        reqs, t = [], 0.0
        if a.poisson:
            while True:
                t += rng.expovariate(a.poisson)
                if t >= a.seconds:
                    break
                reqs.append((t, "-"))
        for count, at in a.bursts:
            reqs.extend((at + i * 0.1 / count, "-") for i in range(count))
    else:
        print("error: give --trace FILE or synthetic traffic (--poisson and/or --burst)", file=sys.stderr)
        return 2
    if not reqs:
        print("error: no requests in the traffic", file=sys.stderr)
        return 2
    reqs.sort()

    limiters = {"token-bucket": TokenBucket(a.limit, a.window, a.capacity or a.limit), "fixed-window": FixedWindow(a.limit, a.window),
                "sliding-log": SlidingLog(a.limit, a.window), "sliding-counter": SlidingCounter(a.limit, a.window)}
    decisions = {name: [] for name in ALGOS}
    admitted = {name: defaultdict(list) for name in ALGOS}
    for t, key in reqs:
        for name in ALGOS:
            ok = limiters[name].allow(key, t)
            decisions[name].append(ok)
            if ok:
                admitted[name][key].append(t)

    results, findings = [], []
    for name in ALGOS:
        n_ok = sum(decisions[name])
        peak = max(max_in_window(ts, a.window) for ts in admitted[name].values()) if n_ok else 0
        results.append({"algorithm": name, "admitted": n_ok, "rejected": len(reqs) - n_ok,
                        "rejection_rate": (len(reqs) - n_ok) / len(reqs), "max_in_window": peak})
        if peak > a.limit:
            findings.append(("LS001", "warning", f"{name} admitted {peak} requests in one {a.window:g} s sliding window (limit {a.limit}, {peak / a.limit:.1f}x)"))
    base = decisions["sliding-log"]
    for name in ALGOS:
        if name == "sliding-log":
            continue
        diff = sum(x != y for x, y in zip(decisions[name], base)) / len(reqs)
        if diff > 0.05:
            findings.append(("LS002", "info", f"{name} decides differently from the exact sliding log on {diff:.1%} of requests"))

    keys = len({k for _, k in reqs})
    if a.json:
        print(json.dumps({"requests": len(reqs), "keys": keys, "limit": a.limit, "window": a.window, "results": results,
                          "findings": [{"code": c, "severity": s, "message": m} for c, s, m in findings]}, indent=2))
        return 0
    span = reqs[-1][0] - reqs[0][0]
    print(f"Traffic: {len(reqs):,} requests, {keys} key(s), {span:,.2f} s; policy {a.limit} per {a.window:g} s"
          f" (token bucket capacity {a.capacity or a.limit})")
    print(f"{'algorithm':<16} {'admitted':>9} {'rejected':>9} {'reject %':>9} {'max in any window':>18}")
    for r in results:
        print(f"{r['algorithm']:<16} {r['admitted']:>9,} {r['rejected']:>9,} {r['rejection_rate']:>8.1%} {r['max_in_window']:>18,}")
    if findings:
        print()
    for c, s, m in findings:
        print(f"{c} [{s}] {m}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
