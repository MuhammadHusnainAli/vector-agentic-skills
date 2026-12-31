---
name: azure-functions-app-developer
description: "Develop Python Azure Function Apps end to end with the v2 programming model: prerequisites (Python 3.11-3.14, Core Tools 4.x, Azurite, VS Code extension), func init/new/start, function_app.py decorators and blueprints, HTTP, timer, queue, Service Bus, Event Hubs, Event Grid blob and Cosmos DB triggers with input/output bindings, host.json with extension bundle [4.0.0, 5.0.0), local.settings.json hygiene, identity-based connections (__fullyQualifiedNamespace, __accountName, __serviceUri), Key Vault references, FastAPI via AsgiFunctionApp, Durable Functions, unit tests with build().get_user_function(), and choosing Flex Consumption, Premium, Dedicated or Container Apps hosting. Lints function_app.py and blueprints (anonymous routes, unregistered blueprints, duplicates, blocking calls in async code, secret literals, run_on_startup timers, mixed v1/v2) and checks host.json/local.settings.json. Use when creating, structuring, debugging or reviewing a Python Azure Functions project before deployment."
metadata:
  category: cloud
  subcategory: azure
  version: "1.0.0"
---

# Azure Functions App Developer

A Function App that works on a laptop can still fail in Azure: a blueprint that was never registered silently drops
functions, a `local.settings.json` value never made it to app settings, a connection string with an account key ends up
in source control, or an HTTP function sleeps on the event loop and stalls every request on the instance. This skill
builds Python Function Apps the current way (v2 decorators, identity-based connections, Flex Consumption hosting) and
checks the project before it ships.

## Trigger Conditions

Activate this skill when the user:
- Creates a new Python Azure Functions project or adds functions/triggers/bindings to one
- Organises a growing `function_app.py` into blueprints, or runs FastAPI on Azure Functions
- Configures `host.json`, `local.settings.json`, app settings, Key Vault references or identity-based connections
- Runs and debugs functions locally (Core Tools, Azurite, VS Code) or writes unit tests for them
- Chooses a hosting plan, or builds Durable Functions orchestrations

Delivery and retry semantics per trigger: [azure-functions-trigger-writer](../../../programming/backend-apis/azure-functions-trigger-writer/SKILL.md).
Deploying: [azure-functions-cli-deployment](../azure-functions-cli-deployment/SKILL.md) and
[azure-functions-cicd-pipeline](../azure-functions-cicd-pipeline/SKILL.md).

## Prerequisites

| Tool | Version (Dec 2026) | Notes |
|------|--------------------|-------|
| Python | 3.11-3.14 GA, 3.15 preview | Match the app's runtime version; Python apps run on Linux |
| Azure Functions Core Tools | 4.x (4.17 stable) | `func --version`; install: [azure-cli-tooling-guide](../azure-cli-tooling-guide/SKILL.md) |
| Azurite | latest | Local Storage emulator (`npm i -g azurite` or VS Code extension); newer Core Tools start it automatically |
| VS Code + Azure Functions extension | latest | F5 debugging, templates |
| `azure-functions` package | 2.x | In `requirements.txt` |

## Project Layout (v2 model)

```
my-func-app/
├── function_app.py          # app = func.FunctionApp(); registers blueprints
├── blueprints/
│   ├── orders_http.py       # bp = func.Blueprint()
│   └── orders_events.py
├── shared/                  # plain helpers, no decorators
├── tests/
├── host.json                # runtime config, extension bundle
├── local.settings.json      # local only, never committed, never deployed
├── requirements.txt         # azure-functions + your deps (used by remote build)
└── .funcignore              # .venv, tests, local.settings.json, .git ...
```

```bash
func init my-func-app --worker-runtime python --model V2
cd my-func-app && python -m venv .venv && source .venv/bin/activate   # .venv\Scripts\activate on Windows
pip install -r requirements.txt
func new --template "Http Trigger" --name get_order --authlevel function
func start                                   # http://localhost:7071/api/<route>
```

## Writing Functions

```python
import json
import logging

import azure.functions as func

from blueprints.orders_events import bp as events_bp

app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)
app.register_functions(events_bp)


@app.route(route="orders/{order_id}", methods=["GET"])
def get_order(req: func.HttpRequest) -> func.HttpResponse:
    order_id = req.route_params.get("order_id")          # route params come from req, not arguments
    return func.HttpResponse(json.dumps({"id": order_id}), mimetype="application/json")


@app.timer_trigger(schedule="0 */5 * * * *", arg_name="timer", run_on_startup=False)
def sweep(timer: func.TimerRequest) -> None:
    if timer.past_due:
        logging.warning("timer is past due")


@app.service_bus_queue_trigger(arg_name="msg", queue_name="orders", connection="ServiceBus")
@app.queue_output(arg_name="audit", queue_name="audit", connection="Storage")
def process_order(msg: func.ServiceBusMessage, audit: func.Out[str]) -> None:
    body = msg.get_body().decode()
    audit.set(body)                                       # idempotent handler: at-least-once delivery
```

Rules:
1. One `FunctionApp` per app, in `function_app.py`; everything else is a `Blueprint` registered with `app.register_functions(bp)`.
2. Default `http_auth_level=FUNCTION`; `ANONYMOUS` only behind Easy Auth/APIM/your own JWT check, and say so in a comment.
3. `connection="ServiceBus"` names a *setting prefix*, not a secret; set `ServiceBus__fullyQualifiedNamespace` and grant the
   app's managed identity a data role (see [references/configuration-and-identity.md](references/configuration-and-identity.md)).
4. `async def` functions must never block: no `time.sleep`, `requests`, sync DB drivers; use `asyncio.sleep`, async SDKs, or plain `def` (runs on a thread pool).
5. Long work in HTTP triggers: respond within 230 s; hand off to a queue or Durable Functions.
6. Handlers are idempotent; triggers deliver at least once.
7. Timers: `run_on_startup=False` in production (true fires on every restart and scale-out).
8. Keep module import fast; Python 3.13+ has a 2-minute indexing limit and Flex hosts must start within 30 s.

## FastAPI on Functions

```python
import azure.functions as func
from fastapi import FastAPI

api = FastAPI(title="Orders")


@api.get("/orders/{order_id}")
async def read_order(order_id: str) -> dict[str, str]:
    return {"id": order_id}


app = func.AsgiFunctionApp(app=api, http_auth_level=func.AuthLevel.ANONYMOUS)  # auth handled by the API itself
```

Set `"extensions": {"http": {"routePrefix": ""}}` in host.json so `/orders/1` isn't served under `/api`. Use this for small
APIs that benefit from scale to zero. Prefer Container Apps
([azure-container-apps-deployer](../azure-container-apps-deployer/SKILL.md)) when the API needs WebSockets, long-lived
streaming, background lifespan tasks, many workers or full control of the ASGI server; FastAPI guidance lives in
[fastapi-deployment-observability](../../../programming/fastapi/fastapi-deployment-observability/SKILL.md).

## Hosting Plans

| Plan | Choose when |
|------|-------------|
| Flex Consumption (default) | Scale to zero, per-function scaling, VNet, 512/2048/4096 MB instances, always-ready for warm starts |
| Premium | Always-warm, deployment slots, Windows (non-Python), very long runs |
| Dedicated | Already paying for an App Service plan |
| Container Apps | Custom container with Functions triggers alongside other Container Apps |
| Linux Consumption | Legacy; Python 3.12 is its last version; don't create new apps on it |

Cold starts: [serverless-cold-start-optimizer](../../../programming/backend-apis/serverless-cold-start-optimizer/SKILL.md).

## Workflow

```
1. SCAFFOLD  -> func init --model V2, venv, requirements.txt, .funcignore, .gitignore local.settings.json
2. DESIGN    -> triggers per workload (trigger-writer skill), blueprints per feature, idempotent handlers
3. CONFIG    -> host.json (bundle [4.0.0, 5.0.0), timeouts, logging), settings with identity-based connections
4. RUN       -> func start (Azurite for storage triggers), debug in VS Code, call endpoints
5. TEST      -> unit tests via build().get_user_function(); integration tests against Azurite/emulators
6. CHECK     -> scripts/function_app_lint.py and scripts/host_json_check.py
7. HAND OFF  -> deploy with the CLI or CI/CD skill; list app settings the target app needs
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| AFD001 | high | Connection string with an account key / SAS / password literal in code |
| AFD002 | high | Blueprint defined but never registered with `register_functions` (its functions never load) |
| AFD003 | high | Duplicate function names or duplicate route + method across the app |
| AFD004 | high | Blocking call (`time.sleep`, `requests.*`) inside an `async def` function |
| AFD005 | medium | Anonymous HTTP route without a comment explaining who authenticates callers |
| AFD006 | medium | Timer trigger with `run_on_startup=True` |
| AFD007 | medium | v1 `function.json` folders next to a v2 `function_app.py` (only one model loads) |
| AFD008 | low | Function mutates module-level state (`global`), which is per instance and not shared |
| AFD009 | low | HTTP function without a return annotation (`-> func.HttpResponse`) |
| AFD010 | high | `local.settings.json` tracked in git or containing real keys (host_json_check.py) |
| AFD011 | medium | host.json: missing/old extension bundle, wrong version, functionTimeout beyond plan limit, no routePrefix for ASGI |

## Output

Project files (`function_app.py`, blueprints, `host.json`, `requirements.txt`, `.funcignore`), the list of app settings and
RBAC roles the deployed app needs, tests, and lint findings by code.

## Scripts

`scripts/function_app_lint.py` parses `function_app.py` and blueprint modules with `ast` and reports AFD001-AFD009.

```bash
python scripts/function_app_lint.py path/to/project          # scans *.py, detects function.json folders
python scripts/function_app_lint.py function_app.py blueprints/ --json
```

`scripts/host_json_check.py` validates `host.json` against the hosting plan and checks `local.settings.json` (AFD010, AFD011).

```bash
python scripts/host_json_check.py host.json --plan flex
python scripts/host_json_check.py host.json --plan consumption --asgi --local-settings local.settings.json
```

Both exit 0 when clean, 1 with high/medium findings, 2 on unreadable input.

## Additional Resources

| File | Content |
|------|---------|
| [triggers-and-bindings.md](references/triggers-and-bindings.md) | v2 decorator code for every common trigger and binding, blueprints, Durable Functions, SDK type bindings |
| [configuration-and-identity.md](references/configuration-and-identity.md) | host.json, local.settings.json, app settings, identity-based connections and roles, Key Vault references |
| [local-dev-and-testing.md](references/local-dev-and-testing.md) | Local run and debug, Azurite, unit and integration tests, troubleshooting |
