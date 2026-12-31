#!/usr/bin/env python3
"""Plan a multipart / block upload that respects object-storage limits, and estimate how long it takes.

Provider limits (verified Dec 2026):
  s3          parts 5 MiB - 5 GiB (last part may be smaller), max 10,000 parts, max object 48.8 TiB (10,000 x 5 GiB;
              S3 raised the object limit to 50 TB in Dec 2025, GovCloud keeps 5 TiB)
  azure-blob  blocks up to 4000 MiB, max 50,000 committed blocks, max blob ~190.7 TiB (service version 2019-12-12+);
              a single Put Blob takes up to 5000 MiB
  gcs         XML API multipart: parts 5 MiB - 5 GiB, max 10,000 parts, max object 5 TiB;
              resumable uploads send chunks that are multiples of 256 KiB

Plan:
  part size   --part-size, or the smallest "round" size (8 MiB, 16 MiB, 32 MiB, ... ) that keeps the part count under
              the limit with headroom (<= 80% of the max parts), never below the provider minimum
  time        size / min(bandwidth, parallel x per-connection throughput), plus per-part request overhead

Findings:
  UPL001 high    object larger than the provider maximum
  UPL002 high    --part-size below the provider minimum (S3/GCS 5 MiB) or above the maximum part/block size
  UPL003 high    --part-size needs more parts/blocks than the provider allows
  UPL004 medium  part count above 80% of the limit: no room to retry with smaller parts or resume differently
  UPL005 medium  GCS resumable chunk size not a multiple of 256 KiB
  UPL006 low     object small enough for a single PUT; multipart adds requests without benefit (< 100 MiB)
  UPL007 low     a single part takes more than 5 minutes at the per-connection speed: failed parts are expensive to retry

Usage:
    python upload_part_plan.py --size 12GiB --provider s3
    python upload_part_plan.py --size 2TiB --provider azure-blob --bandwidth-mbps 1000 --parallel 8
    python upload_part_plan.py --size 600GiB --provider s3 --part-size 32MiB --json

Exit codes: 0 plan without high/medium findings, 1 findings (impossible or risky configuration), 2 bad input.
"""

import argparse
import json
import math
import re
import sys

KiB, MiB, GiB, TiB = 1024, 1024 ** 2, 1024 ** 3, 1024 ** 4
UNITS = {"": 1, "b": 1, "k": 1000, "kb": 1000, "m": 1000 ** 2, "mb": 1000 ** 2, "g": 1000 ** 3, "gb": 1000 ** 3,
         "t": 1000 ** 4, "tb": 1000 ** 4, "kib": KiB, "mib": MiB, "gib": GiB, "tib": TiB}

PROVIDERS = {
    "s3": {"min_part": 5 * MiB, "max_part": 5 * GiB, "max_parts": 10_000, "max_object": 10_000 * 5 * GiB,
           "single_put_max": 5 * GiB, "unit": "part"},
    "azure-blob": {"min_part": 1, "max_part": 4000 * MiB, "max_parts": 50_000, "max_object": 50_000 * 4000 * MiB,
                   "single_put_max": 5000 * MiB, "unit": "block"},
    "gcs": {"min_part": 5 * MiB, "max_part": 5 * GiB, "max_parts": 10_000, "max_object": 5 * TiB,
            "single_put_max": 5 * TiB, "unit": "part"},
}
LADDER = [8 * MiB * 2 ** i for i in range(0, 12)]  # 8 MiB ... 16 GiB (filtered by max_part)
PER_PART_OVERHEAD_S = 0.05  # request setup / signing / round trip per part


def parse_size(text):
    m = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*([a-zA-Z]*)\s*", text or "")
    if not m or m.group(2).lower() not in UNITS:
        raise argparse.ArgumentTypeError(f"invalid size {text!r} (examples: 500MiB, 12GiB, 2TB, 1048576)")
    value = int(float(m.group(1)) * UNITS[m.group(2).lower()])
    if value <= 0:
        raise argparse.ArgumentTypeError("size must be > 0")
    return value


def human(n):
    for unit, size in (("TiB", TiB), ("GiB", GiB), ("MiB", MiB), ("KiB", KiB)):
        if n >= size:
            v = n / size
            return f"{v:.0f} {unit}" if v == int(v) else f"{v:.2f} {unit}"
    return f"{n} B"


def duration(seconds):
    if seconds < 60:
        return f"{seconds:.0f}s"
    if seconds < 3600:
        return f"{seconds / 60:.1f} min"
    return f"{seconds / 3600:.1f} h"


def choose_part(size, p):
    target = p["max_parts"] * 0.8
    for part in LADDER:
        if p["min_part"] <= part <= p["max_part"] and math.ceil(size / part) <= target:
            return part
    # fall back to the smallest size that fits at all
    part = max(p["min_part"], math.ceil(size / p["max_parts"]))
    if p is PROVIDERS["gcs"]:
        part = math.ceil(part / (256 * KiB)) * 256 * KiB
    return min(part, p["max_part"])


def plan(args):
    p = PROVIDERS[args.provider]
    findings = []

    def add(code, sev, msg):
        findings.append({"code": code, "severity": sev, "message": msg})

    size = args.size
    if size > p["max_object"]:
        add("UPL001", "high", f"{human(size)} exceeds the {args.provider} maximum object size {human(p['max_object'])}")
    part = args.part_size or choose_part(size, p)
    if args.part_size:
        if part < p["min_part"]:
            add("UPL002", "high", f"part size {human(part)} below the {args.provider} minimum {human(p['min_part'])}")
        if part > p["max_part"]:
            add("UPL002", "high", f"part size {human(part)} above the {args.provider} maximum {human(p['max_part'])}")
    count = math.ceil(size / part)
    if count > p["max_parts"]:
        need = math.ceil(size / p["max_parts"])
        add("UPL003", "high", f"{count:,} {p['unit']}s needed but {args.provider} allows {p['max_parts']:,}; "
                              f"use parts of at least {human(need)}")
    elif count > p["max_parts"] * 0.8:
        add("UPL004", "medium", f"{count:,} {p['unit']}s is over 80% of the {p['max_parts']:,} limit; use larger parts")
    if args.provider == "gcs" and args.part_size and part % (256 * KiB):
        add("UPL005", "medium", f"GCS resumable chunks must be multiples of 256 KiB; {human(part)} is not")
    if size < 100 * MiB and size <= p["single_put_max"]:
        add("UPL006", "low", f"{human(size)} fits a single PUT/Put Blob; multipart adds requests without benefit")

    per_conn = args.per_connection_mbps * 1e6 / 8
    total_bw = args.bandwidth_mbps * 1e6 / 8
    effective = min(total_bw, per_conn * args.parallel)
    part_seconds = part / per_conn
    if part_seconds > 300:
        add("UPL007", "low", f"one {p['unit']} takes {duration(part_seconds)} at {args.per_connection_mbps:g} Mbit/s per "
                             f"connection; a failure retries the whole {p['unit']}")
    seconds = size / effective + math.ceil(count / args.parallel) * PER_PART_OVERHEAD_S
    return {
        "provider": args.provider, "size_bytes": size, "size": human(size),
        "part_size_bytes": part, "part_size": human(part), "parts": count,
        "last_part": human(size - (count - 1) * part) if count else "0 B",
        "max_parts": p["max_parts"], "parallel": args.parallel,
        "effective_mbps": round(effective * 8 / 1e6, 1), "estimated_seconds": round(seconds, 1),
        "estimated": duration(seconds), "findings": findings,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--size", type=parse_size, required=True, help="object size, e.g. 12GiB, 750MB, 2TiB")
    ap.add_argument("--provider", choices=sorted(PROVIDERS), required=True)
    ap.add_argument("--part-size", type=parse_size, help="evaluate this part/block size instead of choosing one")
    ap.add_argument("--bandwidth-mbps", type=float, default=100.0, help="client uplink in Mbit/s (default 100)")
    ap.add_argument("--per-connection-mbps", type=float, default=50.0,
                    help="throughput one connection reaches in Mbit/s (default 50)")
    ap.add_argument("--parallel", type=int, default=4, help="parts uploaded concurrently (default 4)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.parallel < 1 or args.bandwidth_mbps <= 0 or args.per_connection_mbps <= 0:
        print("error: --parallel >= 1 and bandwidths > 0", file=sys.stderr)
        return 2

    r = plan(args)
    if args.json:
        print(json.dumps(r, indent=2))
    else:
        unit = PROVIDERS[args.provider]["unit"]
        print(f"Upload plan for {r['size']} to {args.provider}")
        print(f"  {(unit.capitalize() + ' size').ljust(20)}{r['part_size']}")
        print(f"  {(unit.capitalize() + 's').ljust(20)}{r['parts']:,} of max {r['max_parts']:,} (last {r['last_part']})")
        print(f"  Parallel uploads    {r['parallel']}")
        print(f"  Effective speed     {r['effective_mbps']} Mbit/s")
        print(f"  Estimated time      {r['estimated']}")
        for f in r["findings"]:
            print(f"{f['code']} [{f['severity']}] {f['message']}")
        sev = [f["severity"] for f in r["findings"]]
        print(f"{len(sev)} finding(s): {sev.count('high')} high, {sev.count('medium')} medium, {sev.count('low')} low")
    return 1 if any(f["severity"] in ("high", "medium") for f in r["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())
