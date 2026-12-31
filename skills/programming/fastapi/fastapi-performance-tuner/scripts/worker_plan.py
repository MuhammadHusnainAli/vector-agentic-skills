#!/usr/bin/env python3
"""Size FastAPI workers, threadpool tokens and instances from load and latency numbers.

Model (per instance):
  - CPU capacity: each request burns --cpu-ms of CPU; a worker process runs Python code on one core at a time,
    so CPU-bound throughput per instance = cores * target_util * 1000 / cpu_ms.
  - Concurrency (Little's law): in-flight requests = rps * latency. Async (`async def`) handlers wait on I/O without
    a thread; sync (`def`) handlers and dependencies hold a threadpool token for their whole duration.
  - AnyIO's default threadpool limiter is 40 tokens per worker process.

Checks:
  WRK001 high    requested rps exceeds the CPU capacity of the given instances
  WRK002 high    sync handlers need more threadpool tokens than the limit (requests queue for a thread)
  WRK003 medium  CPU utilisation at target load above --target-util (no headroom for spikes or GC)
  WRK004 medium  more workers than cores (context switching, more memory, no extra throughput)
  WRK005 low     single instance (no redundancy during deploys or failures)
  WRK006 medium  memory per instance exceeded (workers * --worker-mem-mb > --instance-mem-mb)

Usage:
    python worker_plan.py --rps 800 --p95-ms 120 --cpu-ms 6 --cores 4 --instances 2
    python worker_plan.py --rps 800 --p95-ms 120 --cpu-ms 6 --cores 2 --sync-share 0.5 --threadpool 40 --json

Exit codes: 0 plan fits, 1 high/medium findings, 2 bad arguments.
"""

import argparse
import json
import math
import sys


def positive(v):
    f = float(v)
    if f <= 0:
        raise argparse.ArgumentTypeError("must be > 0")
    return f


def ratio(v):
    f = float(v)
    if not 0 <= f <= 1:
        raise argparse.ArgumentTypeError("must be between 0 and 1")
    return f


def plan(a):
    findings = []
    lat_s = (a.p95_ms if a.p95_ms else a.p50_ms) / 1000.0
    workers = a.workers or a.cores
    cpu_capacity_per_instance = a.cores * a.target_util * 1000.0 / a.cpu_ms
    instances_needed = math.ceil(a.rps / cpu_capacity_per_instance)
    instances = a.instances or max(instances_needed, 2)
    rps_per_instance = a.rps / instances
    util = rps_per_instance * a.cpu_ms / 1000.0 / a.cores
    inflight_total = a.rps * lat_s
    inflight_per_instance = inflight_total / instances
    inflight_per_worker = inflight_per_instance / workers
    sync_threads_per_worker = inflight_per_worker * a.sync_share
    mem = workers * a.worker_mem_mb

    if a.instances and a.instances < instances_needed:
        findings.append(("WRK001", "high", f"{a.rps:.0f} req/s needs {instances_needed} instance(s) at "
                         f"{a.target_util:.0%} CPU; {a.instances} given"))
    if sync_threads_per_worker > a.threadpool:
        findings.append(("WRK002", "high", f"sync handlers hold ~{sync_threads_per_worker:.0f} threads per worker; "
                         f"threadpool limit is {a.threadpool}: convert hot paths to async or raise the limiter"))
    if util > a.target_util + 1e-9:
        findings.append(("WRK003", "medium", f"CPU utilisation {util:.0%} at target load exceeds {a.target_util:.0%}"))
    if workers > a.cores:
        findings.append(("WRK004", "medium", f"{workers} workers on {a.cores:g} core(s)"))
    if instances == 1:
        findings.append(("WRK005", "low", "one instance: no redundancy during deploys or zone failures"))
    if a.instance_mem_mb and mem > a.instance_mem_mb:
        findings.append(("WRK006", "medium", f"{workers} workers x {a.worker_mem_mb:g} MB = {mem:g} MB exceeds "
                         f"{a.instance_mem_mb:g} MB per instance"))

    return {
        "workers_per_instance": workers,
        "instances": instances,
        "instances_needed_for_cpu": instances_needed,
        "cpu_capacity_rps_per_instance": round(cpu_capacity_per_instance, 1),
        "rps_per_instance": round(rps_per_instance, 1),
        "cpu_utilisation": round(util, 3),
        "in_flight_total": round(inflight_total, 1),
        "in_flight_per_worker": round(inflight_per_worker, 1),
        "sync_threads_per_worker": round(sync_threads_per_worker, 1),
        "threadpool_limit": a.threadpool,
        "memory_mb_per_instance": mem,
        "command": f"fastapi run --workers {workers} --proxy-headers",
        "findings": [{"code": c, "severity": s, "message": m} for c, s, m in findings],
    }


def main():
    ap = argparse.ArgumentParser(description="Size FastAPI workers, threadpool and instances (WRK001-WRK006).")
    ap.add_argument("--rps", type=positive, required=True, help="peak requests per second across the service")
    lat = ap.add_mutually_exclusive_group(required=True)
    lat.add_argument("--p95-ms", type=positive, help="p95 latency in ms (preferred for sizing)")
    lat.add_argument("--p50-ms", type=positive, help="median latency in ms")
    ap.add_argument("--cpu-ms", type=positive, required=True, help="CPU milliseconds per request (profile it)")
    ap.add_argument("--cores", type=positive, required=True, help="vCPUs per instance")
    ap.add_argument("--instances", type=int, default=0, help="instances you plan to run (default: computed, min 2)")
    ap.add_argument("--workers", type=int, default=0, help="worker processes per instance (default: one per core)")
    ap.add_argument("--target-util", type=ratio, default=0.6, help="target CPU utilisation (default 0.6)")
    ap.add_argument("--sync-share", type=ratio, default=0.0, help="share of request time spent in sync def code (0-1)")
    ap.add_argument("--threadpool", type=int, default=40, help="AnyIO threadpool tokens per worker (default 40)")
    ap.add_argument("--worker-mem-mb", type=positive, default=150, help="resident memory per worker (default 150)")
    ap.add_argument("--instance-mem-mb", type=positive, default=0, help="memory per instance, to check the fit")
    ap.add_argument("--json", action="store_true", help="print JSON")
    a = ap.parse_args()
    a.cores = float(a.cores)
    if a.workers < 0 or a.instances < 0:
        ap.error("--workers and --instances must be >= 0")
    if a.workers == 0:
        a.workers = int(a.cores) or 1

    r = plan(a)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"Workers per instance        {r['workers_per_instance']}")
        print(f"Instances                   {r['instances']} (CPU needs {r['instances_needed_for_cpu']})")
        print(f"CPU capacity per instance   {r['cpu_capacity_rps_per_instance']} req/s")
        print(f"Load per instance           {r['rps_per_instance']} req/s at {r['cpu_utilisation']:.0%} CPU")
        print(f"In flight                   {r['in_flight_total']} total, {r['in_flight_per_worker']} per worker")
        print(f"Sync threads per worker     {r['sync_threads_per_worker']} of {r['threadpool_limit']}")
        print(f"Memory per instance         {r['memory_mb_per_instance']:g} MB")
        print(f"Command                     {r['command']}")
        for f in r["findings"]:
            print(f"{f['code']} [{f['severity']}] {f['message']}")
        print(f"{len(r['findings'])} finding(s)")
    return 1 if any(f["severity"] in ("high", "medium") for f in r["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())
