#!/usr/bin/env python3
"""Check a FastAPI deployment's database connection budget and size pool_size, max_overflow and max_concurrency.

Every worker process owns its own SQLAlchemy engine (one lifespan dependency per worker), so the peak number of
connections is:

    instances (at max scale) x workers per instance x (pool_size + max_overflow)

That must fit in the database's max_connections minus reserved slots (superuser, migrations, admin tools) and
connections used by other clients (jobs, other services, replicas of a worker tier).

Findings:
  POOL001 high   peak connections exceed the budget: requests will fail with "too many connections"
  POOL002 low    headroom below --target-headroom (default 20%): deploys (old + new pods) and autoscaling can tip over
  POOL003 low    budget per worker below 2 connections: put PgBouncer/pgcat (transaction pooling) in front
  POOL004 low    max_concurrency would exceed the pool's capacity: requests queue inside SQLAlchemy (pool_timeout)
                 instead of in FastAPI, holding worker threads while they wait

Usage:
    python pool_budget.py --instances 4 --workers-per-instance 2 --pool-size 10 --max-overflow 5 --db-max-connections 100
    python pool_budget.py --instances 3 --max-instances 10 --workers-per-instance 1 --pool-size 5 --max-overflow 0 \\
        --db-max-connections 200 --reserved 10 --other-clients 30 --background 2 --json

Exit codes: 0 within budget, 1 over budget (POOL001), 2 invalid arguments.
"""

import argparse
import json
import math
import sys


def positive(v):
    i = int(v)
    if i < 0:
        raise argparse.ArgumentTypeError("must be >= 0")
    return i


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--instances", type=positive, required=True, help="containers/hosts running the API now")
    ap.add_argument("--max-instances", type=positive, help="autoscaling maximum (default: --instances)")
    ap.add_argument("--workers-per-instance", type=positive, default=1, help="processes per instance (fastapi run --workers)")
    ap.add_argument("--pool-size", type=positive, required=True, help="SQLAlchemy pool_size per worker")
    ap.add_argument("--max-overflow", type=positive, default=10, help="SQLAlchemy max_overflow per worker (default 10)")
    ap.add_argument("--db-max-connections", type=positive, required=True, help="database max_connections")
    ap.add_argument("--reserved", type=positive, default=5, help="slots kept for superuser/migrations/admin (default 5)")
    ap.add_argument("--other-clients", type=positive, default=0, help="connections used by other apps/jobs")
    ap.add_argument("--background", type=positive, default=0,
                    help="connections per worker used outside requests (startup checks, background tasks)")
    ap.add_argument("--max-concurrency", type=positive, help="current Depends(get_session, max_concurrency=N)")
    ap.add_argument("--target-headroom", type=float, default=0.2, help="fraction of budget to keep free (default 0.2)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.workers_per_instance == 0 or args.instances == 0 or args.pool_size == 0:
        print("error: --instances, --workers-per-instance and --pool-size must be >= 1", file=sys.stderr)
        return 2
    if not 0 <= args.target_headroom < 1:
        print("error: --target-headroom must be in [0, 1)", file=sys.stderr)
        return 2
    max_instances = max(args.max_instances or args.instances, args.instances)
    workers = max_instances * args.workers_per_instance
    per_worker = args.pool_size + args.max_overflow
    peak = workers * per_worker
    steady = args.instances * args.workers_per_instance * args.pool_size
    budget = args.db_max_connections - args.reserved - args.other_clients
    if budget <= 0:
        print("error: reserved + other clients already use all of max_connections", file=sys.stderr)
        return 2
    headroom = budget - peak
    usable = math.floor(budget * (1 - args.target_headroom))
    cap = usable // workers
    rec_pool = max(1, math.ceil(cap * 2 / 3)) if cap >= 1 else 0
    rec_overflow = max(0, cap - rec_pool)
    current_mc_cap = max(1, per_worker - args.background)
    # max_concurrency follows the pool you actually run; if over budget, follow the max safe pool instead
    over = peak > budget
    rec_mc = max(1, (cap if over else per_worker) - args.background) if cap >= 1 else 0

    findings = []
    if over:
        findings.append(("POOL001", "high", f"peak {peak} connections exceed the budget of {budget} by {peak - budget}"))
    elif headroom < budget * args.target_headroom:
        findings.append(("POOL002", "low", f"headroom {headroom} is below {args.target_headroom:.0%} of the budget "
                                           f"({math.ceil(budget * args.target_headroom)})"))
    if budget / workers < 2:
        findings.append(("POOL003", "low", f"only {budget / workers:.1f} connections per worker; use a transaction "
                                           f"pooler (PgBouncer/pgcat) and keep pool_size small"))
    if args.max_concurrency and args.max_concurrency > current_mc_cap:
        findings.append(("POOL004", "low", f"max_concurrency={args.max_concurrency} exceeds the pool capacity "
                                           f"available to requests ({current_mc_cap}) per worker"))

    result = {
        "workers_at_max_scale": workers, "connections_per_worker": per_worker, "steady_state_connections": steady,
        "peak_connections": peak, "budget": budget, "headroom": headroom,
        "max_safe_per_worker": {"pool_size": rec_pool, "max_overflow": rec_overflow, "connections": cap},
        "recommended_max_concurrency": rec_mc,
        "findings": [{"code": c, "severity": s, "message": m} for c, s, m in findings],
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        rows = [
            ("Workers at max scale", f"{workers} ({max_instances} instance(s) x {args.workers_per_instance})"),
            ("Connections per worker", f"{per_worker} (pool_size {args.pool_size} + max_overflow {args.max_overflow})"),
            ("Steady-state connections", f"{steady}"),
            ("Peak connections", f"{peak}"),
            ("Budget", f"{budget} (max_connections {args.db_max_connections} - reserved {args.reserved}"
                       f" - other clients {args.other_clients})"),
            ("Headroom", f"{headroom}"),
            ("Max safe per worker", f"{cap} connections, e.g. pool_size={rec_pool}, max_overflow={rec_overflow} "
                                    f"(keeps {args.target_headroom:.0%} free)"),
            ("max_concurrency", f"{rec_mc} per worker ({'max safe' if over else 'current'} pool capacity"
                                f" - {args.background} background)"),
        ]
        for k, v in rows:
            print(f"{k:<29}{v}")
        if findings:
            print()
            for c, s, m in findings:
                print(f"{c} [{s}] {m}")
        print(f"\n{'OVER BUDGET' if peak > budget else 'Within budget'}: {peak}/{budget} connections at peak")
    return 1 if peak > budget else 0


if __name__ == "__main__":
    sys.exit(main())
