#!/usr/bin/env python3
"""Size database connection pools from traffic and query time, with queueing (Erlang C) and database limits.

Model:
  hold time       time a request holds a connection = queries per request x query time (+ in-transaction app time)
  offered load    a = requests/s per instance x hold time  (Little's law: busy connections on average)
  pool per inst.  smallest pool where the probability of waiting for a connection (Erlang C) <= --max-wait-prob,
                  or evaluate a given --pool
  total           pool x max instances (autoscaling ceiling) vs database max_connections (minus reserved)
  database        busy connections fleet-wide vs what the database can run in parallel (~ cores x 2)

Warnings:
  PS001 total connections at max scale exceed the database limit: add a pooler (PgBouncer/RDS Proxy/ProxySQL) or shrink pools
  PS002 fleet-wide busy connections exceed the database's parallel capacity: queries will queue inside the database;
        cache, add replicas, shard or speed up queries
  PS003 pool larger than --max-pool per instance: big pools increase contention, rarely throughput
  PS004 connections held more than 100 ms per request: long transactions or app work inside transactions
  PS005 the given --pool makes requests wait for connections more than --max-wait-prob

Usage:
    python pool_size.py --rps 2000 --instances 20 --max-instances 40 --queries-per-request 3 --query-ms 2 --db-max-connections 500 --db-cores 32
    python pool_size.py --rps 500 --instances 10 --query-ms 5 --pool 5 --json

Exit codes: 0 plan, 1 plan with warnings, 2 bad arguments.
"""

import argparse
import json
import math
import sys


def erlang_c(c, a):
    """Probability that an arrival waits, for c servers and offered load a (Erlangs). 1.0 if unstable."""
    if c <= a:
        return 1.0
    term, s = 1.0, 1.0                 # a^k / k! accumulated iteratively for numerical stability
    for k in range(1, c):
        term *= a / k
        s += term
    term *= a / c                      # a^c / c!
    top = term * c / (c - a)
    return top / (s + top)


def positive(v):
    f = float(v)
    if f <= 0:
        raise argparse.ArgumentTypeError("must be > 0")
    return f


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rps", type=positive, required=True, help="requests/s per instance that use the database")
    ap.add_argument("--instances", type=int, required=True, help="instances (pods/processes with their own pool) at normal load")
    ap.add_argument("--max-instances", type=int, help="autoscaling ceiling (default: --instances)")
    ap.add_argument("--queries-per-request", type=positive, default=1)
    ap.add_argument("--query-ms", type=positive, required=True, help="average query time in ms")
    ap.add_argument("--tx-app-ms", type=float, default=0, help="app time spent while holding a connection inside a transaction")
    ap.add_argument("--pool", type=int, help="evaluate this pool size instead of recommending one")
    ap.add_argument("--max-wait-prob", type=float, default=0.05, help="acceptable probability of waiting for a connection (default 0.05)")
    ap.add_argument("--max-pool", type=int, default=50)
    ap.add_argument("--db-max-connections", type=int, default=500)
    ap.add_argument("--db-reserved", type=int, default=20, help="connections reserved for admin/migrations/replication (default 20)")
    ap.add_argument("--db-cores", type=int, default=16, help="database CPU cores (parallel capacity ~ cores x 2)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.instances < 1 or (a.max_instances is not None and a.max_instances < a.instances) or (a.pool is not None and a.pool < 1):
        print("error: --instances >= 1, --max-instances >= --instances, --pool >= 1", file=sys.stderr)
        return 2
    max_inst = a.max_instances or a.instances
    hold_s = (a.queries_per_request * a.query_ms + a.tx_app_ms) / 1000
    load = a.rps * hold_s
    if a.pool:
        pool = a.pool
    else:
        pool = max(2, math.ceil(load))
        while erlang_c(pool, load) > a.max_wait_prob:
            pool += 1
    p_wait = erlang_c(pool, load)
    mean_wait_ms = p_wait * hold_s * 1000 / (pool - load) if pool > load else float("inf")
    total_normal, total_max = pool * a.instances, pool * max_inst
    allowed = a.db_max_connections - a.db_reserved
    busy_fleet = load * a.instances
    db_parallel = a.db_cores * 2
    warn = []
    if total_max > allowed:
        warn.append(("PS001", f"{total_max} connections at {max_inst} instances exceed {allowed} allowed: use a pooler in transaction mode "
                              f"(server pool ~{db_parallel}) or pools of {max(1, allowed // max_inst)} per instance"))
    if busy_fleet > db_parallel:
        warn.append(("PS002", f"{busy_fleet:,.0f} busy connections fleet-wide vs ~{db_parallel} the database runs in parallel: queries queue in the database"))
    if pool > a.max_pool:
        warn.append(("PS003", f"pool of {pool} per instance; above {a.max_pool} more connections rarely add throughput"))
    if hold_s * 1000 > 100:
        warn.append(("PS004", f"each request holds a connection {hold_s * 1000:,.0f} ms: shorten transactions, move app work outside them"))
    if a.pool and p_wait > a.max_wait_prob:
        warn.append(("PS005", f"pool {pool}: {p_wait:.0%} of requests wait for a connection (mean {mean_wait_ms:,.1f} ms)"))
    rows = [
        ("Connection hold time", f"{hold_s * 1000:,.1f} ms per request"),
        ("Busy connections per instance", f"{load:,.2f} on average (Little's law)"),
        ("Pool per instance", f"{pool}" + ("" if a.pool else f" (smallest with wait probability <= {a.max_wait_prob:.0%})")),
        ("Wait for a connection", f"{p_wait:.1%} of requests, mean {mean_wait_ms:,.2f} ms (Erlang C)"),
        ("Total connections", f"{total_normal} now, {total_max} at {max_inst} instances (DB allows {allowed})"),
        ("Database concurrency", f"{busy_fleet:,.0f} busy fleet-wide vs ~{db_parallel} parallel capacity ({a.db_cores} cores x 2)"),
    ]
    if a.json:
        print(json.dumps({"hold_ms": hold_s * 1000, "offered_load": load, "pool": pool, "wait_probability": p_wait,
                          "mean_wait_ms": mean_wait_ms, "total_connections": total_normal, "total_at_max": total_max,
                          "busy_fleet": busy_fleet, "warnings": [{"code": c, "message": m} for c, m in warn]}, indent=2))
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
