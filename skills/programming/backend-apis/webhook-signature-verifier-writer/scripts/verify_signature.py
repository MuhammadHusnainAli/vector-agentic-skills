#!/usr/bin/env python3
"""Verify (or create) webhook signatures for common providers, using only the standard library.

Schemes (HMAC-SHA256 over the raw body bytes):
  stripe     header 'Stripe-Signature: t=<ts>,v1=<hex>[,v1=...]'      signed: "<ts>.<body>"                    hex
  github     header 'X-Hub-Signature-256: sha256=<hex>'               signed: body                             hex
  slack      headers 'X-Slack-Request-Timestamp' + 'X-Slack-Signature: v0=<hex>'   signed: "v0:<ts>:<body>"      hex
  shopify    header 'X-Shopify-Hmac-Sha256: <base64>'                 signed: body                             base64
  standard   Standard Webhooks / Svix: 'webhook-id', 'webhook-timestamp', 'webhook-signature: v1,<base64> ...'
             signed: "<id>.<ts>.<body>", secret 'whsec_<base64 key>'                                           base64
  hmac       generic: --signature is hex or base64 of HMAC-SHA256(body)

Checks: signature match (constant-time), timestamp within --tolerance seconds (stripe, slack, standard).

Usage:
    python verify_signature.py --provider stripe --secret whsec_... --body body.json --signature "t=1767225600,v1=5257a8..." --now 1767225630
    python verify_signature.py --provider slack --secret S --body body.txt --timestamp 1767225600 --signature v0=... --now 1767225610
    python verify_signature.py --provider standard --secret whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw --body b.json --id msg_1 --timestamp 1767225600 --sign

Exit codes: 0 valid (or signature printed with --sign), 1 invalid, 2 bad arguments.
"""

import argparse
import base64
import hashlib
import hmac
import sys
import time


def mac(key, msg):
    return hmac.new(key, msg, hashlib.sha256).digest()


def standard_key(secret):
    raw = secret.removeprefix("whsec_")
    try:
        return base64.b64decode(raw)
    except ValueError:
        raise ValueError("standard webhooks secret must be 'whsec_' + base64")


def expected(provider, secret, body, ts, msg_id):
    s = secret.encode()
    if provider == "stripe":
        return mac(s, f"{ts}.".encode() + body).hex()
    if provider == "github":
        return "sha256=" + mac(s, body).hex()
    if provider == "slack":
        return "v0=" + mac(s, f"v0:{ts}:".encode() + body).hex()
    if provider == "shopify":
        return base64.b64encode(mac(s, body)).decode()
    if provider == "standard":
        return "v1," + base64.b64encode(mac(standard_key(secret), f"{msg_id}.{ts}.".encode() + body)).decode()
    return mac(s, body).hex()


def candidates(provider, header):
    """Signatures present in the header value, and the timestamp if the header carries it (Stripe)."""
    if provider == "stripe":
        parts = [p.split("=", 1) for p in header.split(",") if "=" in p]
        ts = next((v for k, v in parts if k.strip() == "t"), None)
        return [v for k, v in parts if k.strip() == "v1"], ts
    if provider == "standard":
        return header.split(), None
    return [header.strip()], None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--provider", required=True, choices=["stripe", "github", "slack", "shopify", "standard", "hmac"])
    ap.add_argument("--secret", required=True)
    ap.add_argument("--body", required=True, help="file with the exact raw request body (or - for stdin)")
    ap.add_argument("--signature", help="signature header value")
    ap.add_argument("--timestamp", help="timestamp header (slack, standard)")
    ap.add_argument("--id", dest="msg_id", help="message id header (standard)")
    ap.add_argument("--now", type=int, help="current Unix time (default: now)")
    ap.add_argument("--tolerance", type=int, default=300, help="max age of the timestamp in seconds (default 300)")
    ap.add_argument("--sign", action="store_true", help="print the signature header value instead of verifying")
    a = ap.parse_args()
    try:
        body = sys.stdin.buffer.read() if a.body == "-" else open(a.body, "rb").read()
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    now = a.now if a.now is not None else int(time.time())
    if a.provider == "standard" and not a.msg_id:
        print("error: --id is required for standard webhooks", file=sys.stderr)
        return 2

    try:
        if a.sign:
            ts = a.timestamp or str(now)
            sig = expected(a.provider, a.secret, body, ts, a.msg_id)
            print(f"t={ts},v1={sig}" if a.provider == "stripe" else sig)
            return 0
        if not a.signature:
            print("error: --signature is required (or use --sign)", file=sys.stderr)
            return 2
        sigs, header_ts = candidates(a.provider, a.signature)
        ts = header_ts or a.timestamp
        if a.provider in ("stripe", "slack", "standard"):
            if not ts or not ts.isdigit():
                print("INVALID: missing or malformed timestamp")
                return 1
            age = now - int(ts)
            if abs(age) > a.tolerance:
                print(f"INVALID: timestamp is {age} s old (tolerance {a.tolerance} s): possible replay")
                return 1
        want = expected(a.provider, a.secret, body, ts, a.msg_id)
        if a.provider == "hmac":
            options = {want, base64.b64encode(bytes.fromhex(want)).decode()}
            ok = any(hmac.compare_digest(s.encode(), o.encode()) for s in sigs for o in options)
        else:
            ok = any(hmac.compare_digest(s.encode(), want.encode()) for s in sigs)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if ok:
        print(f"VALID: {a.provider} signature matches ({len(body)} body bytes)")
        return 0
    print(f"INVALID: no {a.provider} signature matches; check the secret, that the body is the raw bytes (not re-serialised JSON), "
          "and the encoding")
    return 1


if __name__ == "__main__":
    sys.exit(main())
