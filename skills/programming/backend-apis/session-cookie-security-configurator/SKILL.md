---
name: session-cookie-security-configurator
description: "Configure secure, scalable browser sessions with cookies: HttpOnly, Secure, SameSite (Lax, Strict, None) and the __Host- prefix, host-only vs Domain cookies, idle and absolute timeouts, session ID generation and rotation on login and privilege change (session fixation), server-side session stores (Redis) vs signed/encrypted cookie sessions, CSRF defences (SameSite plus synchronizer or double-submit tokens, Origin checks), logout and revocation, session sizing and store capacity at high traffic, and framework settings for Express, Django, Rails, Spring, ASP.NET, FastAPI and Next.js. Ships cookie_audit.py, which reads Set-Cookie headers (from a file or curl -I) and reports session cookies without HttpOnly or Secure, broken SameSite and prefix rules, cookies shared across subdomains, sessions that live too long, tokens or emails in script-readable cookies, and oversized cookies. Use when setting up login sessions, a backend-for-frontend, or reviewing cookie security."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Session Cookie Security Configurator

For browser apps, an HttpOnly cookie holding an opaque session ID (or a backend-for-frontend session) is still the most
secure way to keep users logged in. Scripts can't read it, so XSS can't steal it, and the server can revoke it at once.
The details decide whether it's actually secure: one missing `Secure`, a `Domain=.example.com` that hands the session to
every subdomain, or a session ID not rotated at login. This skill configures sessions end to end and audits real
`Set-Cookie` headers with `scripts/cookie_audit.py`.

## Trigger Conditions

Activate this skill when the user:
- Implements login sessions or a backend-for-frontend for a SPA
- Configures cookie settings in a web framework
- Needs CSRF protection, session timeouts or logout behaviour
- Reviews cookies from a security scan or pen test

Token-based APIs: [jwt-auth-flow-implementer](../jwt-auth-flow-implementer/SKILL.md). OAuth login: [oauth2-oidc-integration-guide](../oauth2-oidc-integration-guide/SKILL.md). Redis sizing:
[redis-cache-strategy-designer](../redis-cache-strategy-designer/SKILL.md).

## The Session Cookie

```
Set-Cookie: __Host-session=<128-bit random, base64url>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=28800
```

| Attribute | Why |
|-----------|-----|
| `__Host-` prefix | Browser enforces Secure, Path=/, no Domain: subdomains can't set or read it |
| `HttpOnly` | Not readable from JavaScript |
| `Secure` | HTTPS only |
| `SameSite=Lax` (Strict for high-risk apps) | Not sent on cross-site POSTs: first line of CSRF defence |
| No `Domain` | Host-only |
| `Max-Age` matching the absolute timeout, or none (browser-session cookie) | Bounded lifetime |

## Workflow

```
1. MODEL     -> server-side store (opaque ID) vs encrypted cookie session (references/session-design.md)
2. COOKIE    -> attributes above; framework settings
3. LIFECYCLE -> create on login, rotate ID on login and privilege change, idle + absolute timeout, logout destroys server-side
4. CSRF      -> SameSite + token for state-changing requests + Origin check
5. SCALE     -> store sizing, TTLs, replication, sticky-free design
6. AUDIT     -> curl -sI https://app/login | python scripts/cookie_audit.py -
```

## Audit Codes (cookie_audit.py)

| Code | Severity | Problem |
|------|----------|---------|
| CA001 | error | Session cookie without HttpOnly |
| CA002 | error | No Secure |
| CA003 | error | SameSite=None without Secure |
| CA004 | error | Cookie prefix rules broken |
| CA005 | warn | No SameSite on session cookie |
| CA006 | warn | SameSite=None on session cookie |
| CA007 | warn | Domain attribute on session cookie |
| CA008 | warn | Session lives too long |
| CA009 | warn | Token or email in a script-readable cookie |
| CA010 | info | Session cookie without __Host- prefix |
| CA011 | warn | Cookie over 4096 bytes |

## Scripts

```bash
python scripts/cookie_audit.py headers.txt [--session-pattern REGEX] [--max-session 1209600] [--now TS] [--json]
```
Exit codes: 0 clean, 1 errors or warnings, 2 no Set-Cookie headers or unreadable input.

## Output

Session design, cookie settings per framework, lifecycle and timeout rules, CSRF approach, store sizing, audit results.

## Additional Resources

| File | Content |
|------|---------|
| [session-design.md](references/session-design.md) | Server-side vs cookie sessions, ID generation, rotation, timeouts, logout, CSRF, scaling the store |
| [framework-settings.md](references/framework-settings.md) | Secure cookie and session settings for Express, Django, Rails, Spring, ASP.NET Core, FastAPI/Starlette, Next.js |
