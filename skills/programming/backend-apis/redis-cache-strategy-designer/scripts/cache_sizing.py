#!/usr/bin/env python3
"""Size a Redis (or Memcached) cache: hit rate from a Zipf popularity model, database load after the cache, memory,
shards, the hottest key's load and stampede risk.

Model:
  popularity   item i of N is requested with probability proportional to 1 / i^s (Zipf, s ~ 0.8-1.2 for real traffic)
  hit rate     share of requests for the K cached items = H(K, s) / H(N, s)  (generalised harmonic numbers)
  DB reads     reads x (1 - hit rate)
  memory       K x (key + value + per-key overhead) x (1 + fragmentation) x (1 + replicas)
  shards       max(memory per primary / usable GB per node, ops / ops per shard)
  hottest key  reads / H(N, s)  (all on one shard)
  stampede     requests arriving while one miss refills = hottest key rate x fill time

Warnings:
  RC001 hottest key exceeds half a shard's ops: replicate it, add a local in-process cache, or split the key
  RC002 more than --stampede-limit concurrent misses on expiry: single-flight, early refresh or stale-while-revalidate
  RC003 database reads after the cache exceed --db-limit
  RC004 values over 100 KB (big keys block the event loop and the network)
  RC005 estimated hit rate below --target-hit

Usage:
    python cache_sizing.py --items 50000000 --cache-items 5000000 --reads 800000 --value-bytes 1200
    python cache_sizing.py --items 2000000 --cache-gb 4 --reads 50000 --zipf 0.9 --value-bytes 2000 --json

Exit codes: 0 plan, 1 plan with warnings, 2 bad arguments.
"""

import argparse
import json
import math
import sys

EXACT = 20000


def harmonic(n, s):
    """Generalised harmonic number H(n, s) = sum_{i=1..n} i^-s (exact head + integral tail)."""
    n = int(n)
    m = min(n, EXACT)
    head = sum(i ** -s for i in range(1, m + 1))
    if n <= m:
        return head
    a, b = m + 0.5, n + 0.5
    tail = math.log(b / a) if abs(s - 1) < 1e-9 else (b ** (1 - s) - a ** (1 - s)) / (1 - s)
    return head + tail


def positive(v):
    f = float(v)
    if f <= 0:
        raise argparse.ArgumentTypeError("must be > 0")
    return f


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", type=positive, required=True, help="distinct items that can be requested")
    size = ap.add_mutually_exclusive_group(required=True)
    size.add_argument("--cache-items", type=positive, help="items the cache holds")
    size.add_argument("--cache-gb", type=positive, help="cache memory for data (derive items from sizes)")
    ap.add_argument("--reads", type=positive, required=True, help="cache reads per second")
    ap.add_argument("--writes", type=float, default=0, help="writes/s that invalidate or update cache entries")
    ap.add_argument("--zipf", type=positive, default=1.0, help="Zipf exponent s (default 1.0)")
    ap.add_argument("--value-bytes", type=positive, default=1000)
    ap.add_argument("--key-bytes", type=positive, default=40)
    ap.add_argument("--overhead-bytes", type=positive, default=70, help="per-key overhead (Redis ~50-90 B)")
    ap.add_argument("--fragmentation", type=float, default=0.2, help="memory fragmentation allowance (default 0.2)")
    ap.add_argument("--replicas", type=int, default=1, help="replicas per primary (default 1)")
    ap.add_argument("--node-gb", type=positive, default=25, help="usable data GB per node (default 25)")
    ap.add_argument("--shard-ops", type=positive, default=100000, help="ops/s per shard (default 100k)")
    ap.add_argument("--fill-ms", type=positive, default=20, help="time to rebuild one entry on a miss (default 20 ms)")
    ap.add_argument("--stampede-limit", type=positive, default=10)
    ap.add_argument("--db-limit", type=positive, default=50000, help="database reads/s it can take (default 50k)")
    ap.add_argument("--target-hit", type=float, default=0.9)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.replicas < 0 or a.fragmentation < 0:
        print("error: --replicas and --fragmentation must be >= 0", file=sys.stderr)
        return 2

    per_item = a.key_bytes + a.value_bytes + a.overhead_bytes
    k = a.cache_items if a.cache_items else a.cache_gb * 1e9 / (per_item * (1 + a.fragmentation))
    k = min(k, a.items)
    hn = harmonic(a.items, a.zipf)
    hit = harmonic(k, a.zipf) / hn
    db_reads = a.reads * (1 - hit)
    mem_primary = k * per_item * (1 + a.fragmentation) / 1e9
    ops = a.reads + a.writes + db_reads                      # gets + invalidations + refills
    shards = max(1, math.ceil(mem_primary / a.node_gb), math.ceil(ops / a.shard_ops))
    hottest = a.reads / hn
    stampede = hottest * a.fill_ms / 1000
    warn = []
    if hottest > a.shard_ops * 0.5:
        warn.append(("RC001", f"hottest key gets {hottest:,.0f} reads/s on one shard: add a short-TTL in-process cache, read replicas or key copies (key#1..n)"))
    if stampede > a.stampede_limit:
        warn.append(("RC002", f"{stampede:,.0f} concurrent misses when the hottest key expires: use single-flight locks, early probabilistic refresh or stale-while-revalidate"))
    if db_reads > a.db_limit:
        warn.append(("RC003", f"{db_reads:,.0f} DB reads/s after the cache exceeds {a.db_limit:,.0f}/s: cache more items or reduce misses"))
    if a.value_bytes > 100_000:
        warn.append(("RC004", f"{a.value_bytes:,.0f}-byte values are big keys: compress, split or store elsewhere"))
    if hit < a.target_hit:
        warn.append(("RC005", f"estimated hit rate {hit:.1%} is below the {a.target_hit:.0%} target: cache more items or check the access pattern"))
    rows = [
        ("Popularity model", f"Zipf s={a.zipf:g} over {a.items:,.0f} items"),
        ("Cached items", f"{k:,.0f} ({k / a.items:.1%} of items)"),
        ("Estimated hit rate", f"{hit:.1%}"),
        ("DB reads after cache", f"{db_reads:,.0f}/s (of {a.reads:,.0f} reads/s)"),
        ("Memory per copy", f"{mem_primary:,.1f} GB ({per_item:,.0f} B per item, {a.fragmentation:.0%} fragmentation)"),
        ("Total memory", f"{mem_primary * (1 + a.replicas):,.1f} GB with {a.replicas} replica(s)"),
        ("Cache operations", f"{ops:,.0f}/s"),
        ("Shards (primaries)", f"{shards} ({mem_primary / shards:,.1f} GB and {ops / shards:,.0f} ops/s each)"),
        ("Hottest key", f"{hottest:,.0f} reads/s"),
        ("Stampede on expiry", f"{stampede:,.1f} concurrent refills for the hottest key"),
    ]
    if a.json:
        print(json.dumps({"cached_items": k, "hit_rate": hit, "db_reads": db_reads, "memory_gb_per_copy": mem_primary,
                          "shards": shards, "hottest_key_rps": hottest, "stampede": stampede,
                          "warnings": [{"code": c, "message": m} for c, m in warn]}, indent=2))
    else:
        w = max(len(x) for x, _ in rows)
        for x, v in rows:
            print(f"{x:<{w}}  {v}")
        if warn:
            print()
        for c, m in warn:
            print(f"{c} [warn] {m}")
    return 1 if warn else 0


if __name__ == "__main__":
    sys.exit(main())
