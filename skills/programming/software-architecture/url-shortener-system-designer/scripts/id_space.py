#!/usr/bin/env python3
"""Short-ID sizing: key space per length, collision odds for random IDs, retry rates, guessability and exhaustion time.

For an alphabet of size A and length L the key space is S = A^L. With N IDs issued:
  counter/sequence IDs     need S >= N (no collisions by construction)
  random IDs, no check     P(any collision) = 1 - exp(-N(N-1) / 2S)      (birthday bound)
  random IDs + DB check    last insert collides with probability N/S, needing about S/(S-N) attempts
  guessability             a random guess hits a live ID with probability N/S (matters for unlisted/private links)
  exhaustion               years until N reaches S at --per-day issuance

Recommendations: shortest length for each strategy (counter fits; random with retry rate <= --max-retry at end of life;
random without check with P(any collision) <= --max-collision; private links with guess rate <= --max-guess).

Findings:
  ID001 warning --length cannot hold --ids identifiers
  ID002 warning --length with random IDs: P(any collision) above 1% (a uniqueness check and retry are mandatory)
  ID003 warning --length: guess hit rate above --max-guess (enumerable if links are meant to be private)

Usage:
    python id_space.py --ids 36.5B                          # table for base62, lengths 4-12
    python id_space.py --ids 36.5B --per-day 10M --length 7 --alphabet base58
    python id_space.py --ids 1M --alphabet "0123456789abcdefghjkmnpqrstvwxyz" --json

Exit codes: 0 no warnings, 1 warnings for --length, 2 bad arguments.
"""

import argparse
import json
import math
import re
import sys

ALPHABETS = {
    "base62": "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "base58": "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz",
    "base36": "0123456789abcdefghijklmnopqrstuvwxyz",
    "base32": "0123456789abcdefghjkmnpqrstvwxyz",          # Crockford
    "base64url": "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_",
    "hex": "0123456789abcdef",
}
SUFFIX = {"": 1, "k": 1e3, "m": 1e6, "b": 1e9, "g": 1e9, "t": 1e12}


def count(text):
    m = re.fullmatch(r"\s*([\d.]+)\s*([kKmMbBgGtT]?)\s*", text)
    if not m:
        raise argparse.ArgumentTypeError(f"{text!r}: expected a number with optional k/M/B/T suffix")
    v = float(m.group(1)) * SUFFIX[m.group(2).lower()]
    if v <= 0:
        raise argparse.ArgumentTypeError("must be > 0")
    return v


def metrics(a, length, n, per_day):
    space = float(a) ** length
    fill = n / space
    p_any = -math.expm1(-n * (n - 1) / (2 * space))
    retry = fill if fill < 1 else math.inf
    years = (space / per_day / 365) if per_day else None
    return {"length": length, "space": space, "fill": fill, "p_any_collision": p_any, "retry_rate_end": retry,
            "attempts_end": (1 / (1 - fill)) if fill < 1 else math.inf, "guess_rate": min(fill, 1.0), "years_to_exhaust": years}


def fmt_sci(x):
    if x == 0:
        return "0"
    if math.isinf(x):
        return "inf"
    return f"{x:.1e}" if x < 1e-3 or x >= 1e6 else f"{x:,.4f}".rstrip("0").rstrip(".")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ids", type=count, required=True, help="identifiers issued over the system's lifetime (e.g. 36.5B)")
    ap.add_argument("--alphabet", default="base62", help="base62 (default), base58, base36, base32, base64url, hex, or the characters")
    ap.add_argument("--length", type=int, help="evaluate one length (default: table)")
    ap.add_argument("--per-day", type=count, help="IDs issued per day, for exhaustion time")
    ap.add_argument("--max-retry", type=float, default=0.01, help="acceptable collision retry rate at end of life (default 0.01)")
    ap.add_argument("--max-collision", type=float, default=1e-6, help="acceptable P(any collision) without checks (default 1e-6)")
    ap.add_argument("--max-guess", type=float, default=1e-6, help="acceptable guess hit rate for private links (default 1e-6)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    chars = ALPHABETS.get(a.alphabet, a.alphabet)
    if len(chars) < 2 or len(set(chars)) != len(chars):
        print("error: alphabet needs at least 2 distinct characters", file=sys.stderr)
        return 2
    if a.length is not None and not 1 <= a.length <= 64:
        print("error: --length must be 1..64", file=sys.stderr)
        return 2
    base, n = len(chars), a.ids

    def shortest(pred):
        for length in range(1, 129):
            if pred(metrics(base, length, n, a.per_day)):
                return length
        return None

    rec = {
        "counter": shortest(lambda m: m["space"] >= n),
        "random_with_check": shortest(lambda m: m["retry_rate_end"] <= a.max_retry),
        "random_no_check": shortest(lambda m: m["p_any_collision"] <= a.max_collision),
        "private_links": shortest(lambda m: m["guess_rate"] <= a.max_guess and m["retry_rate_end"] <= a.max_retry),
    }
    if a.length:
        rows = [metrics(base, a.length, n, a.per_day)]
    else:
        lo = max(1, (rec["counter"] or 1) - 2)
        rows = [metrics(base, length, n, a.per_day) for length in range(lo, max(rec.values()) + 1)]

    findings = []
    if a.length:
        m = rows[0]
        if m["space"] < n:
            findings.append(("ID001", "warning", f"length {a.length} holds {m['space']:,.0f} IDs, fewer than {n:,.0f}"))
        elif m["p_any_collision"] > 0.01:
            findings.append(("ID002", "warning", f"random length-{a.length} IDs collide with probability {fmt_sci(m['p_any_collision'])} "
                                                 f"over {n:,.0f} IDs: enforce uniqueness and retry"))
        if m["guess_rate"] > a.max_guess:
            findings.append(("ID003", "warning", f"a random guess hits a live ID with probability {fmt_sci(m['guess_rate'])}: "
                                                 f"links are enumerable; use length >= {rec['private_links']} for private links"))

    if a.json:
        print(json.dumps({"alphabet_size": base, "ids": n, "rows": rows, "recommended_length": rec,
                          "findings": [{"code": c, "severity": s, "message": msg} for c, s, msg in findings]},
                         indent=2, default=lambda x: None))
        return 1 if findings else 0

    print(f"Alphabet of {base} characters ({chars[:12]}{'...' if base > 12 else ''}), {n:,.0f} IDs over the lifetime")
    head = f"{'len':>3}  {'key space':>10}  {'fill':>9}  {'P(any collision)':>16}  {'retry at end':>12}  {'guess hit':>9}"
    if a.per_day:
        head += f"  {'years to exhaust':>16}"
    print(head)
    for m in rows:
        line = (f"{m['length']:>3}  {fmt_sci(m['space']):>10}  {fmt_sci(m['fill']):>9}  {fmt_sci(m['p_any_collision']):>16}"
                f"  {fmt_sci(m['retry_rate_end']) if m['fill'] < 1 else 'full':>12}  {fmt_sci(m['guess_rate']):>9}")
        if a.per_day:
            line += f"  {m['years_to_exhaust']:>16,.1f}"
        print(line)
    print("\nShortest length by strategy:")
    print(f"  counter / sequence (encode an integer)      {rec['counter']}")
    print(f"  random + uniqueness check and retry         {rec['random_with_check']}  (retry rate <= {a.max_retry:g} at end of life)")
    print(f"  random without any check                    {rec['random_no_check']}  (P(any collision) <= {a.max_collision:g})")
    print(f"  private / unlisted links                    {rec['private_links']}  (guess hit <= {a.max_guess:g})")
    if findings:
        print()
    for c, s, msg in findings:
        print(f"{c} [{s}] {msg}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
