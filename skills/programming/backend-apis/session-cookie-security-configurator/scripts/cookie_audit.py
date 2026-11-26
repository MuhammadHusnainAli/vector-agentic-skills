#!/usr/bin/env python3
"""Audit Set-Cookie headers for session security.

Input: a file (or - for stdin) with Set-Cookie headers, one per line. Accepts "Set-Cookie: ..." lines, raw HTTP response
headers (other headers are ignored), or bare "name=value; attrs" lines.

Session-like cookies are those whose name matches --session-pattern (default: sess|sid|session|token|auth|jwt|login|remember).

Checks:
  CA001 error  session-like cookie without HttpOnly (readable by any script: XSS steals the session)
  CA002 error  cookie without Secure (sent over plain HTTP)
  CA003 error  SameSite=None without Secure (rejected by browsers)
  CA004 error  __Host- prefix rules broken (needs Secure, Path=/, no Domain) or __Secure- without Secure
  CA005 warn   SameSite missing on a session-like cookie (set Lax or Strict explicitly)
  CA006 warn   SameSite=None on a session-like cookie (cross-site requests carry it: CSRF exposure)
  CA007 warn   Domain attribute on a session-like cookie (shared with every subdomain)
  CA008 warn   session-like cookie lives longer than --max-session seconds (default 1209600 = 14 days)
  CA009 warn   value looks like a JWT or contains an email address in a cookie scripts can read
  CA010 info   session-like cookie without the __Host- prefix
  CA011 warn   cookie larger than 4096 bytes (browsers drop it)

Usage:
    python cookie_audit.py headers.txt [--max-session 1209600] [--json]
    curl -sI https://app.example.com/login | python cookie_audit.py -

Exit codes: 0 no errors or warnings, 1 errors or warnings, 2 no Set-Cookie headers found or unreadable input.
"""

import argparse
import email.utils
import json
import re
import sys
import time

JWT = re.compile(r"^eyJ[\w-]+\.eyJ[\w-]+\.[\w-]*$")
EMAIL = re.compile(r"[\w.+-]+(@|%40)[\w-]+\.[\w.-]+")


def parse(line):
    parts = [p.strip() for p in line.split(";")]
    if "=" not in parts[0]:
        return None
    name, value = parts[0].split("=", 1)
    attrs = {}
    for p in parts[1:]:
        if not p:
            continue
        k, _, v = p.partition("=")
        attrs[k.strip().lower()] = v.strip()
    return name.strip(), value.strip().strip('"'), attrs, line


def lifetime(attrs, now):
    if "max-age" in attrs:
        try:
            return int(attrs["max-age"])
        except ValueError:
            return None
    if "expires" in attrs:
        dt = email.utils.parsedate_to_datetime(attrs["expires"]) if attrs["expires"] else None
        return int(dt.timestamp() - now) if dt else None
    return None              # session cookie (until browser close)


def audit(cookies, session_rx, max_session, now):
    found = []
    for name, value, attrs, raw in cookies:
        add = lambda code, sev, msg: found.append({"code": code, "severity": sev, "cookie": name, "message": msg})
        session = bool(session_rx.search(name))
        secure, httponly = "secure" in attrs, "httponly" in attrs
        samesite = attrs.get("samesite", "").lower()
        if session and not httponly:
            add("CA001", "error", "session cookie without HttpOnly")
        if not secure:
            add("CA002", "error", "no Secure attribute")
        if samesite == "none" and not secure:
            add("CA003", "error", "SameSite=None requires Secure")
        if name.startswith("__Host-") and (not secure or attrs.get("path") != "/" or "domain" in attrs):
            add("CA004", "error", "__Host- cookies need Secure, Path=/ and no Domain")
        if name.startswith("__Secure-") and not secure:
            add("CA004", "error", "__Secure- cookies need Secure")
        if session and not samesite:
            add("CA005", "warn", "no SameSite; set Lax (or Strict) explicitly")
        if session and samesite == "none":
            add("CA006", "warn", "SameSite=None: sent on cross-site requests; needs CSRF tokens, prefer Lax/Strict")
        if session and "domain" in attrs:
            add("CA007", "warn", f"Domain={attrs['domain']} shares the session with all subdomains; use a host-only cookie")
        life = lifetime(attrs, now)
        if session and life is not None and life > max_session:
            add("CA008", "warn", f"lives {life // 86400} days; limit sessions (idle and absolute timeouts)")
        if not httponly and (JWT.match(value) or EMAIL.search(value)):
            add("CA009", "warn", "readable by scripts and holds a token or email address")
        if session and not name.startswith("__Host-"):
            add("CA010", "info", f"consider __Host-{name} (locks the cookie to this host, Secure, Path=/)")
        if len(raw.encode()) > 4096:
            add("CA011", "warn", f"{len(raw.encode())} bytes; browsers drop cookies over 4096 bytes")
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("input", help="file with Set-Cookie headers, or - for stdin")
    ap.add_argument("--session-pattern", default=r"sess|sid|session|token|auth|jwt|login|remember")
    ap.add_argument("--max-session", type=int, default=14 * 86400)
    ap.add_argument("--now", type=int, help="Unix time for Expires calculations (default: now)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        text = sys.stdin.read() if a.input == "-" else open(a.input, encoding="utf-8").read()
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    cookies = []
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"set-cookie\s*:\s*(.*)", line, re.I)
        if m:
            line = m.group(1)
        elif ":" in line.split("=")[0] or not line or line.startswith(("HTTP/", "#")):
            continue
        c = parse(line)
        if c:
            cookies.append(c)
    if not cookies:
        print("error: no Set-Cookie headers found", file=sys.stderr)
        return 2
    found = audit(cookies, re.compile(a.session_pattern, re.I), a.max_session, a.now or time.time())
    order = {"error": 0, "warn": 1, "info": 2}
    found.sort(key=lambda f: (order[f["severity"]], f["code"], f["cookie"]))
    if a.json:
        print(json.dumps(found, indent=2))
    else:
        for f in found:
            print(f"{f['code']} [{f['severity']}] {f['cookie']}: {f['message']}")
        c = {s: sum(f["severity"] == s for f in found) for s in order}
        print(f"\n{len(cookies)} cookie(s): {c['error']} error(s), {c['warn']} warning(s), {c['info']} info")
    return 1 if any(f["severity"] in ("error", "warn") for f in found) else 0


if __name__ == "__main__":
    sys.exit(main())
