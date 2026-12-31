#!/usr/bin/env python3
"""Lint a Dockerfile for a FastAPI (or any Python ASGI) service.

Checks:
  FDO001 high    container runs as root (no USER instruction, or USER root/0 in the final stage)
  FDO002 high    `fastapi dev` or `--reload` in CMD/ENTRYPOINT (development server in production)
  FDO003 high    .env or secrets copied into the image, or secret-looking ENV/ARG values
  FDO004 medium  base image unpinned (no tag or :latest)
  FDO005 medium  shell-form CMD/ENTRYPOINT (PID 1 is /bin/sh; SIGTERM never reaches the server -> no graceful shutdown)
  FDO006 medium  `COPY . .` before dependencies are installed (every code change re-installs dependencies)
  FDO007 medium  pip install without --no-cache-dir (or uv without --no-cache / cache mount) in the final image
  FDO008 medium  no --proxy-headers on fastapi run/uvicorn (wrong scheme and client IP behind a load balancer)
  FDO009 low     single-stage build that installs build tooling (gcc, build-essential) into the runtime image
  FDO010 low     EXPOSE port differs from the --port the server listens on
  FDO011 low     no HEALTHCHECK and no note that the platform probes the app (informational)
  FDO012 medium  apt-get install without --no-install-recommends or without cleaning /var/lib/apt/lists

Usage:
    python dockerfile_lint.py Dockerfile [--json] [--platform-probes]

  --platform-probes  the orchestrator (Kubernetes, Container Apps, App Service) probes the app; skip FDO011

Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable input.
"""

import argparse
import json
import re
import sys

SECRET_ENV = re.compile(r"^(ENV|ARG)\s+\S*(SECRET|PASSWORD|TOKEN|API_?KEY|CONNECTION_?STRING)\S*\s*[= ]\s*\S+", re.I)
SERVER = re.compile(r"\b(fastapi\s+run|uvicorn|gunicorn|hypercorn|granian)\b")


def logical_lines(text):
    """Join backslash continuations; yield (line_number, instruction, args)."""
    buf, start = "", 0
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not buf and (not line.strip() or line.lstrip().startswith("#")):
            continue
        if not buf:
            start = i
        if line.endswith("\\"):
            buf += line[:-1] + " "
            continue
        buf += line
        parts = buf.strip().split(None, 1)
        yield start, parts[0].upper(), parts[1] if len(parts) > 1 else ""
        buf = ""
    if buf:
        parts = buf.strip().split(None, 1)
        yield start, parts[0].upper(), parts[1] if len(parts) > 1 else ""


def lint(text, platform_probes=False):
    lines = list(logical_lines(text))
    findings = []

    def add(code, sev, line, msg):
        findings.append({"code": code, "severity": sev, "line": line, "message": msg})

    stages = [i for i, (_, ins, _) in enumerate(lines) if ins == "FROM"]
    if not stages:
        raise ValueError("no FROM instruction; is this a Dockerfile?")
    final_start = stages[-1]
    final = lines[final_start:]
    multi_stage = len(stages) > 1

    for ln, ins, args in lines:
        if ins == "FROM":
            image = args.split()[0]
            if image.lower() != "scratch" and "@sha256:" not in image:
                name_part = image.split("/")[-1]
                if ":" not in name_part or name_part.endswith(":latest"):
                    add("FDO004", "medium", ln, f"base image '{image}' is not pinned to a version tag or digest")
        if SECRET_ENV.match(f"{ins} {args}"):
            add("FDO003", "high", ln, "secret value baked into the image with ENV/ARG; inject it at runtime")
        if ins in ("COPY", "ADD"):
            srcs = args.split()[:-1]
            if any(s.removeprefix("./") in (".env", "secrets", ".env.production") or s.endswith((".pem", ".key"))
                   for s in srcs):
                add("FDO003", "high", ln, f"secret file copied into the image ({' '.join(srcs)})")
        if ins == "RUN" and "apt-get install" in args:
            if "--no-install-recommends" not in args or "rm -rf /var/lib/apt/lists" not in args:
                add("FDO012", "medium", ln, "apt-get install without --no-install-recommends and list cleanup")

    # dependency-install ordering and caches (final stage only)
    copy_all_line = None
    for ln, ins, args in final:
        if ins == "COPY" and re.match(r"^(--\S+\s+)*\.\s+\S+$", args) and "--from" not in args:
            copy_all_line = copy_all_line or ln
        if ins == "RUN" and re.search(r"\b(pip|uv pip|uv sync|poetry) (install|sync)|\buv sync\b", args):
            if copy_all_line and copy_all_line < ln:
                add("FDO006", "medium", copy_all_line, "COPY . before installing dependencies; copy pyproject/lock files first")
                copy_all_line = None
            if re.search(r"\bpip install\b", args) and "--no-cache-dir" not in args and "--mount=type=cache" not in args:
                add("FDO007", "medium", ln, "pip install without --no-cache-dir (or a cache mount) bloats the image")
        if ins == "RUN" and not multi_stage and re.search(r"\b(build-essential|gcc|g\+\+|python3-dev|libpq-dev)\b", args):
            add("FDO009", "low", ln, "build tools in a single-stage image; build wheels in a builder stage")

    user = None
    for ln, ins, args in final:
        if ins == "USER":
            user = (ln, args.strip())
    if user is None:
        add("FDO001", "high", final[0][0], "no USER in the final stage; the server runs as root")
    elif user[1].split(":")[0] in ("root", "0"):
        add("FDO001", "high", user[0], "final USER is root")

    run_cmds = [(ln, ins, args) for ln, ins, args in final if ins in ("CMD", "ENTRYPOINT")]
    expose = [(ln, args.split()[0].split("/")[0]) for ln, ins, args in final if ins == "EXPOSE" and args.split()]
    for ln, ins, args in run_cmds:
        exec_form = args.lstrip().startswith("[")
        if exec_form:
            try:
                argv = json.loads(args)
            except json.JSONDecodeError:
                argv = [args]
            cmdline = " ".join(str(a) for a in argv)
        else:
            cmdline = args
            if SERVER.search(args) and not args.lstrip().startswith("exec "):
                add("FDO005", "medium", ln, f"shell-form {ins}; use exec form: {ins} [\"fastapi\", \"run\", ...]")
        if re.search(r"\bfastapi\s+dev\b", cmdline) or "--reload" in cmdline:
            add("FDO002", "high", ln, "development server settings (fastapi dev / --reload) in the image command")
        if SERVER.search(cmdline) and "--proxy-headers" not in cmdline and "gunicorn" not in cmdline:
            add("FDO008", "medium", ln, "no --proxy-headers; behind a load balancer the app sees the proxy's IP and http://")
        m = re.search(r"--port[ =](\d+)", cmdline)
        port = m.group(1) if m else ("8000" if SERVER.search(cmdline) else None)
        if port and expose and all(p != port for _, p in expose):
            add("FDO010", "low", expose[0][0], f"EXPOSE {expose[0][1]} but the server listens on {port}")

    if not platform_probes and not any(ins == "HEALTHCHECK" for _, ins, _ in final):
        add("FDO011", "low", final[0][0], "no HEALTHCHECK; fine if the platform probes /health (use --platform-probes)")

    findings.sort(key=lambda f: (f["line"], f["code"]))
    return findings


def main():
    ap = argparse.ArgumentParser(description="Lint a FastAPI Dockerfile (FDO001-FDO012).")
    ap.add_argument("dockerfile", help="path to the Dockerfile")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--platform-probes", action="store_true", help="the platform probes health; skip FDO011")
    args = ap.parse_args()
    try:
        with open(args.dockerfile, encoding="utf-8") as fh:
            findings = lint(fh.read(), args.platform_probes)
    except FileNotFoundError:
        print(f"error: {args.dockerfile}: no such file or directory", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"error: {args.dockerfile}: {e}", file=sys.stderr)
        return 2
    counts = {k: sum(f["severity"] == k for f in findings) for k in ("high", "medium", "low")}
    if args.json:
        print(json.dumps({"file": args.dockerfile, "findings": findings, "counts": counts}, indent=2))
    else:
        for f in findings:
            print(f"{f['code']} [{f['severity']}] {args.dockerfile}:{f['line']}: {f['message']}")
        print(f"{len(findings)} finding(s): {counts['high']} high, {counts['medium']} medium, {counts['low']} low")
    return 1 if counts["high"] or counts["medium"] else 0


if __name__ == "__main__":
    sys.exit(main())
