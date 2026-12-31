#!/usr/bin/env python3
"""Rank Azure compute options for a workload and say which skill to open next.

Applies the decision rules from the azure-cloud-master skill: hard constraints rule an option out
(for example Windows on Flex Consumption, GPUs on App Service), soft preferences add or subtract points.
The output lists every option with its score and the reasons, best first.

Inputs (flags, or the same keys in a JSON object passed with --spec):
  workload          api | event | job | web | static | container | microservices | vm
  runtime           python | node | dotnet | java | go | powershell | other   (default python)
  os                linux | windows                                           (default linux)
  max_duration_min  longest single execution / request in minutes
  steady_rps        typical sustained requests per second
  services          number of independently deployed services (default 1)
  needs_vnet, scale_to_zero, gpu, custom_container, slots   booleans

Usage:
    python azure_service_picker.py --workload api --runtime python --scale-to-zero --needs-vnet
    python azure_service_picker.py --workload job --max-duration-min 90 --gpu
    python azure_service_picker.py --spec workload.json --json

Exit codes: 0 recommendation printed, 2 invalid input.
"""

import argparse
import json
import sys

WORKLOADS = ("api", "event", "job", "web", "static", "container", "microservices", "vm")
RUNTIMES = ("python", "node", "dotnet", "java", "go", "powershell", "other")
BOOL_KEYS = ("needs_vnet", "scale_to_zero", "gpu", "custom_container", "slots")
SPEC_KEYS = {"workload", "runtime", "os", "max_duration_min", "steady_rps", "services", *BOOL_KEYS}

OPTIONS = {
    "functions-flex": ("Azure Functions, Flex Consumption plan", "azure-functions-app-developer"),
    "functions-premium": ("Azure Functions, Premium plan", "azure-functions-app-developer"),
    "functions-dedicated": ("Azure Functions, Dedicated (App Service) plan", "azure-functions-app-developer"),
    "container-apps": ("Azure Container Apps (apps and jobs)", "azure-container-apps-deployer"),
    "app-service": ("Azure App Service", "azure-app-service-deployer"),
    "aks": ("Azure Kubernetes Service", "azure-cloud-master (references/service-selection.md)"),
    "vm": ("Virtual machines / VM Scale Sets", "azure-cloud-master (references/service-selection.md)"),
    "static-web-apps": ("Azure Static Web Apps", "azure-cloud-master (references/service-selection.md)"),
}

HTTP_LIMIT_MIN = 230 / 60  # every Functions plan: HTTP response within 230 s


class Score:
    def __init__(self, key):
        self.key = key
        self.points = 0
        self.excluded = False
        self.reasons = []

    def add(self, pts, reason):
        self.points += pts
        sign = "+" if pts > 0 else ("-" if pts < 0 else " ")
        self.reasons.append(f"{sign}{abs(pts)} {reason}")

    def exclude(self, reason):
        self.excluded = True
        self.reasons.append(f"x  {reason}")


def evaluate(w):
    wl, rt, osname = w["workload"], w["runtime"], w["os"]
    dur, rps, svcs = w["max_duration_min"], w["steady_rps"], w["services"]
    s = {k: Score(k) for k in OPTIONS}

    # ---- Functions, all plans
    for k in ("functions-flex", "functions-premium", "functions-dedicated"):
        f = s[k]
        if wl == "event":
            f.add(3, "event-driven triggers are what Functions is built for")
        elif wl == "api":
            f.add(1, "HTTP triggers work for small APIs")
        elif wl == "job":
            f.add(1, "timer / queue triggered jobs fit")
        elif wl in ("web", "static", "vm"):
            f.add(-3, f"'{wl}' workloads are a poor fit for Functions")
        elif wl in ("container", "microservices"):
            f.add(-1, "container-first or many-service workloads fit Container Apps better")
        if wl == "api" and dur is not None and dur > HTTP_LIMIT_MIN:
            f.add(-2, "HTTP responses must finish within 230 s; needs Durable Functions or a queue")
        if w["gpu"]:
            f.exclude("no GPU support on Functions plans")
        if rt == "other":
            f.add(-1, "unsupported language needs a custom handler")
        if rt == "python" and osname == "windows":
            f.exclude("Python function apps run on Linux only")

    flex = s["functions-flex"]
    if osname == "windows":
        flex.exclude("Flex Consumption is Linux only")
    if w["scale_to_zero"]:
        flex.add(2, "scales to zero with per-execution billing")
    if w["needs_vnet"]:
        flex.add(1, "VNet integration supported (subnet delegated to Microsoft.App/environments)")
    if w["slots"]:
        flex.add(-2, "no deployment slots (rolling updates in preview)")
    if w["custom_container"]:
        flex.add(-1, "custom container images are preview on Flex")
    if rps is not None and rps >= 200:
        flex.add(-1, "high steady load is often cheaper on reserved capacity")
    flex.add(1, "recommended Functions plan for new apps")

    prem = s["functions-premium"]
    if w["scale_to_zero"]:
        prem.add(-3, "always at least one billed instance")
    if w["slots"]:
        prem.add(2, "deployment slots supported")
    if osname == "windows":
        prem.add(1, "Windows supported")
    if dur is not None and dur > 60:
        prem.add(1, "long executions with warm instances")
    if rps is not None and rps >= 200:
        prem.add(1, "warm instances suit steady load")

    ded = s["functions-dedicated"]
    if w["scale_to_zero"]:
        ded.add(-3, "no scale to zero, no event-driven scale")
    if w["slots"]:
        ded.add(1, "deployment slots supported")
    if rps is not None and rps >= 200:
        ded.add(1, "predictable load on an existing plan")
    ded.add(-1, "only worth it with spare App Service plan capacity")

    # ---- Container Apps
    ca = s["container-apps"]
    if osname == "windows":
        ca.exclude("Linux containers only")
    gains = {"api": (3, "containerised HTTP APIs (FastAPI, etc.) are the default fit"),
             "container": (3, "runs any container image"),
             "job": (2, "Container Apps jobs: manual, scheduled or event-driven"),
             "microservices": (2, "multiple services with Dapr, revisions and internal ingress"),
             "event": (1, "KEDA scalers for queues and streams"),
             "web": (1, "can host web front ends")}
    if wl in gains:
        ca.add(*gains[wl])
    if w["scale_to_zero"]:
        ca.add(2, "scale to zero via HTTP or KEDA rules")
    if w["needs_vnet"]:
        ca.add(1, "environment deploys into your VNet")
    if w["gpu"]:
        ca.add(2, "serverless GPU workload profiles")
    if w["custom_container"]:
        ca.add(1, "custom image is the native deployment unit")
    if w["slots"]:
        ca.add(1, "revisions with traffic splitting replace slots")
    if dur is not None and dur > HTTP_LIMIT_MIN and wl == "job":
        ca.add(1, "jobs run as long as their replica timeout allows")
    if svcs >= 10:
        ca.add(-1, "very large service counts may need AKS-level control")

    # ---- App Service
    app = s["app-service"]
    if w["gpu"]:
        app.exclude("no GPU SKUs")
    gains = {"web": (3, "classic web apps with slots and Easy Auth"),
             "api": (2, "code or container deploy for APIs"),
             "container": (1, "custom containers supported")}
    if wl in gains:
        app.add(*gains[wl])
    if wl in ("job", "event"):
        app.add(-2, "background/event work fits Functions or Container Apps jobs")
    if w["scale_to_zero"]:
        app.add(-3, "no scale to zero")
    if w["slots"]:
        app.add(2, "deployment slots with swap")
    if osname == "windows":
        app.add(1, "Windows hosting supported")
    if rps is not None and rps >= 200:
        app.add(1, "steady traffic on reserved instances")

    # ---- AKS
    aks = s["aks"]
    if svcs >= 10 or wl == "microservices" and svcs >= 5:
        aks.add(3, f"{svcs} services justify a Kubernetes platform")
    else:
        aks.add(-2, "Kubernetes operational cost is not justified for few services")
    if w["gpu"]:
        aks.add(1, "GPU node pools")
    if w["scale_to_zero"]:
        aks.add(-1, "scale to zero needs extra components")
    if osname == "windows":
        aks.add(1, "Windows node pools")

    # ---- VMs
    vm = s["vm"]
    if wl == "vm":
        vm.add(4, "OS-level control or lift-and-shift")
    else:
        vm.add(-3, "you own patching, scaling and availability")
    if w["gpu"]:
        vm.add(1, "GPU VM sizes")
    if w["scale_to_zero"]:
        vm.add(-1, "scale to zero only with VMSS automation")

    # ---- Static Web Apps
    swa = s["static-web-apps"]
    if wl == "static":
        swa.add(5, "static front end with global distribution and managed API")
    else:
        swa.exclude("only for static sites / SPAs")

    return sorted(s.values(), key=lambda x: (x.excluded, -x.points, list(OPTIONS).index(x.key)))


def parse_bool(v, key):
    if isinstance(v, bool):
        return v
    raise ValueError(f"'{key}' must be true or false")


def normalise(raw):
    unknown = set(raw) - SPEC_KEYS
    if unknown:
        raise ValueError(f"unknown key(s): {', '.join(sorted(unknown))}")
    w = {"workload": raw.get("workload"), "runtime": raw.get("runtime") or "python",
         "os": raw.get("os") or "linux", "max_duration_min": raw.get("max_duration_min"),
         "steady_rps": raw.get("steady_rps"), "services": raw.get("services") or 1}
    if w["workload"] not in WORKLOADS:
        raise ValueError(f"workload must be one of: {', '.join(WORKLOADS)}")
    if w["runtime"] not in RUNTIMES:
        raise ValueError(f"runtime must be one of: {', '.join(RUNTIMES)}")
    if w["os"] not in ("linux", "windows"):
        raise ValueError("os must be linux or windows")
    for k in ("max_duration_min", "steady_rps"):
        if w[k] is not None and (not isinstance(w[k], (int, float)) or w[k] < 0):
            raise ValueError(f"'{k}' must be a non-negative number")
    if not isinstance(w["services"], int) or w["services"] < 1:
        raise ValueError("'services' must be a positive integer")
    for k in BOOL_KEYS:
        w[k] = parse_bool(raw.get(k, False), k)
    return w


def main():
    ap = argparse.ArgumentParser(description="Rank Azure compute options for a workload.")
    ap.add_argument("--spec", help="JSON file with the workload keys (flags override it)")
    ap.add_argument("--workload", choices=WORKLOADS)
    ap.add_argument("--runtime", choices=RUNTIMES)
    ap.add_argument("--os", choices=("linux", "windows"))
    ap.add_argument("--max-duration-min", type=float)
    ap.add_argument("--steady-rps", type=float)
    ap.add_argument("--services", type=int)
    for k in BOOL_KEYS:
        ap.add_argument("--" + k.replace("_", "-"), action="store_true", default=None)
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args()

    raw = {}
    if args.spec:
        try:
            with open(args.spec, encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, json.JSONDecodeError) as e:
            print(f"error: cannot read spec {args.spec}: {e}", file=sys.stderr)
            return 2
        if not isinstance(raw, dict):
            print("error: spec must be a JSON object", file=sys.stderr)
            return 2
    for k in SPEC_KEYS:
        v = getattr(args, k, None)
        if v is not None:
            raw[k] = v
    try:
        w = normalise(raw)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    ranked = evaluate(w)
    best = next((r for r in ranked if not r.excluded), None)
    if args.json:
        print(json.dumps({"workload": w, "recommendation": best.key if best else None,
                          "ranking": [{"option": r.key, "name": OPTIONS[r.key][0], "score": r.points,
                                       "excluded": r.excluded, "reasons": r.reasons,
                                       "next_skill": OPTIONS[r.key][1]} for r in ranked]}, indent=2))
        return 0

    flags = ", ".join(k for k in BOOL_KEYS if w[k]) or "none"
    print(f"Workload: {w['workload']} / {w['runtime']} / {w['os']}; flags: {flags}")
    for i, r in enumerate(ranked, 1):
        status = "excluded" if r.excluded else f"score {r.points:+d}"
        print(f"\n{i}. {OPTIONS[r.key][0]} ({status})")
        for reason in r.reasons:
            print(f"     {reason}")
    if best:
        print(f"\nRecommendation: {OPTIONS[best.key][0]}")
        print(f"Next skill: {OPTIONS[best.key][1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
