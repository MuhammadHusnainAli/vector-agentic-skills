#!/usr/bin/env python3
"""Back-of-envelope capacity estimate: requests per second, storage, bandwidth, cache size and servers, with formulas shown.

Traffic comes from daily active users and actions per user (--dau with --writes-per-user/--reads-per-user) or from
totals (--writes-per-day/--reads-per-day). Counts accept k, M, B/G suffixes (100M, 2.5k); sizes accept B, KB, MB, GB, TB
(decimal) and KiB, MiB, GiB, TiB.

  average rate   = per day / 86,400                      peak rate = average x --peak-factor
  storage        = writes per day x --object-size        retained  = per year x --retention-years x --replication
  ingress        = writes x object size                  egress    = reads x --response-size
  cache          = --cache-fraction x one day of read volume (the 80/20 rule; repeated reads of the same object shrink it)
  servers        = peak requests / (--server-rps x --target-util)

Notes (info only):
  CE001 peak writes above 5,000/s: one relational primary is at risk; plan sharding, batching or a write-scalable store
  CE002 retained data above 10 TB: plan partitioning/sharding, tiered storage and backup/restore times
  CE003 peak egress above 10 Gbit/s: put a CDN or edge cache in front
  CE004 cache above 1 TB: cache only the hot set (measure reuse) or shard the cache cluster

Usage:
    python estimate.py --dau 100M --writes-per-user 2 --reads-per-user 100 --object-size 1KB --response-size 2KB
    python estimate.py --writes-per-day 3.3M --reads-per-day 330M --object-size 500B --retention-years 10 --json

Exit codes: 0 estimate printed, 2 bad arguments.
"""

import argparse
import json
import math
import re
import sys

DAY = 86_400
COUNT = {"": 1, "k": 1e3, "m": 1e6, "b": 1e9, "g": 1e9, "t": 1e12}
SIZE = {"b": 1, "kb": 1e3, "mb": 1e6, "gb": 1e9, "tb": 1e12, "kib": 2 ** 10, "mib": 2 ** 20, "gib": 2 ** 30, "tib": 2 ** 40}


def count(text):
    m = re.fullmatch(r"\s*([\d.]+)\s*([kKmMbBgGtT]?)\s*", str(text))
    if not m:
        raise argparse.ArgumentTypeError(f"{text!r}: expected a number with optional k/M/B suffix")
    return float(m.group(1)) * COUNT[m.group(2).lower()]


def size(text):
    m = re.fullmatch(r"\s*([\d.]+)\s*([a-zA-Z]*)\s*", str(text))
    unit = (m.group(2).lower() if m else "") or "b"
    if not m or unit not in SIZE:
        raise argparse.ArgumentTypeError(f"{text!r}: expected a size such as 500B, 2KB, 1.5MiB")
    return float(m.group(1)) * SIZE[unit]


def human_bytes(n):
    for unit in ("B", "KB", "MB", "GB", "TB", "PB", "EB"):
        if abs(n) < 1000 or unit == "EB":
            return f"{n:,.0f} {unit}" if unit == "B" else f"{n:,.1f} {unit}"
        n /= 1000


def human_rate(bps):
    return f"{human_bytes(bps)}/s ({bps * 8 / 1e9:,.2f} Gbit/s)"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dau", type=count, help="daily active users")
    ap.add_argument("--writes-per-user", type=float, default=0, help="writes per user per day")
    ap.add_argument("--reads-per-user", type=float, default=0, help="reads per user per day")
    ap.add_argument("--writes-per-day", type=count, help="total writes per day (instead of DAU x per-user)")
    ap.add_argument("--reads-per-day", type=count, help="total reads per day (instead of DAU x per-user)")
    ap.add_argument("--object-size", type=size, default=size("1KB"), help="bytes stored per write (default 1KB)")
    ap.add_argument("--response-size", type=size, help="bytes returned per read (default: object size)")
    ap.add_argument("--retention-years", type=float, default=5)
    ap.add_argument("--replication", type=float, default=3, help="copies stored (default 3)")
    ap.add_argument("--peak-factor", type=float, default=3, help="peak / average (default 3)")
    ap.add_argument("--cache-fraction", type=float, default=0.2, help="share of a day's read volume to cache (default 0.2)")
    ap.add_argument("--server-rps", type=count, default=count("5k"), help="requests per second one app server handles (default 5k)")
    ap.add_argument("--target-util", type=float, default=0.7, help="planned utilisation of app servers (default 0.7)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.writes_per_day is None and a.reads_per_day is None and a.dau is None:
        print("error: give --dau with per-user rates, or --writes-per-day/--reads-per-day", file=sys.stderr)
        return 2
    if a.peak_factor < 1 or not 0 < a.target_util <= 1 or not 0 <= a.cache_fraction <= 1 or a.replication < 1 or a.retention_years < 0:
        print("error: --peak-factor >= 1, 0 < --target-util <= 1, 0 <= --cache-fraction <= 1, --replication >= 1", file=sys.stderr)
        return 2
    writes = a.writes_per_day if a.writes_per_day is not None else (a.dau or 0) * a.writes_per_user
    reads = a.reads_per_day if a.reads_per_day is not None else (a.dau or 0) * a.reads_per_user
    if writes + reads <= 0:
        print("error: no traffic: set per-user rates or per-day totals", file=sys.stderr)
        return 2
    resp = a.response_size if a.response_size is not None else a.object_size

    w_avg, r_avg = writes / DAY, reads / DAY
    w_peak, r_peak = w_avg * a.peak_factor, r_avg * a.peak_factor
    store_day = writes * a.object_size
    store_year = store_day * 365
    retained = store_year * a.retention_years
    retained_rep = retained * a.replication
    ingress, egress = store_day / DAY, reads * resp / DAY
    cache = a.cache_fraction * reads * resp
    peak_total = w_peak + r_peak
    servers = max(2, math.ceil(peak_total / (a.server_rps * a.target_util)))

    notes = []
    if w_peak > 5000:
        notes.append(("CE001", f"peak writes {w_peak:,.0f}/s: one relational primary is at risk; plan sharding, batching or a write-scalable store"))
    if retained_rep > 10e12:
        notes.append(("CE002", f"{human_bytes(retained_rep)} retained: plan partitioning, tiered storage and restore times"))
    if egress * a.peak_factor * 8 > 10e9:
        notes.append(("CE003", f"peak egress {egress * a.peak_factor * 8 / 1e9:,.1f} Gbit/s: serve through a CDN or edge cache"))
    if cache > 1e12:
        notes.append(("CE004", f"cache {human_bytes(cache)}: cache only the measured hot set, or shard the cache cluster"))

    if a.json:
        print(json.dumps({
            "writes_per_day": writes, "reads_per_day": reads, "write_rps_avg": w_avg, "write_rps_peak": w_peak,
            "read_rps_avg": r_avg, "read_rps_peak": r_peak, "storage_per_day_bytes": store_day,
            "storage_per_year_bytes": store_year, "retained_bytes": retained, "retained_replicated_bytes": retained_rep,
            "ingress_bytes_per_s": ingress, "egress_bytes_per_s": egress, "egress_peak_bytes_per_s": egress * a.peak_factor,
            "cache_bytes": cache, "app_servers": servers,
            "notes": [{"code": c, "message": m} for c, m in notes]}, indent=2))
        return 0

    rw = f"1:{reads / writes:,.0f}" if writes else "reads only"
    rows = [
        ("Traffic", None),
        ("Writes", f"{writes:,.0f}/day = {w_avg:,.0f}/s avg, {w_peak:,.0f}/s peak (x{a.peak_factor:g})"),
        ("Reads", f"{reads:,.0f}/day = {r_avg:,.0f}/s avg, {r_peak:,.0f}/s peak  (write:read {rw})"),
        ("Storage", None),
        ("New data", f"{human_bytes(store_day)}/day = writes x {human_bytes(a.object_size)}; {human_bytes(store_year)}/year"),
        ("Retained", f"{human_bytes(retained)} over {a.retention_years:g} years; {human_bytes(retained_rep)} with {a.replication:g}x replication"),
        ("Bandwidth", None),
        ("Ingress", f"{human_rate(ingress)} avg"),
        ("Egress", f"{human_rate(egress)} avg, {human_rate(egress * a.peak_factor)} peak"),
        ("Memory", None),
        ("Cache", f"{human_bytes(cache)} = {a.cache_fraction:g} x one day of reads ({human_bytes(reads * resp)})"),
        ("Compute", None),
        ("App servers", f"{servers} = {peak_total:,.0f} peak req/s / ({a.server_rps:,.0f} req/s x {a.target_util:g} utilisation)"),
    ]
    for k, v in rows:
        print(k if v is None else f"  {k:<12} {v}")
    if notes:
        print()
    for c, m in notes:
        print(f"{c} [info] {m}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
