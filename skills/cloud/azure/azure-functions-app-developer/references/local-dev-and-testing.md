# Local Development and Testing

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
azurite --silent --location .azurite &   # only if your Core Tools doesn't manage Azurite for you
func start                           # newer Core Tools: `func run` (func start stays as an alias)
func start --functions get_order process_order   # load a subset
func start --port 7072 --cors http://localhost:5173
```

- HTTP functions: `http://localhost:7071/api/<route>`. Auth levels are not enforced locally.
- Non-HTTP functions can be invoked through the admin endpoint:
  `curl -X POST http://localhost:7071/admin/functions/sweep -H "Content-Type: application/json" -d '{"input": ""}'`.
- Service Bus / Event Hubs have no full local emulator for every feature: use the Service Bus emulator (Docker) or a dev
  namespace with your `az login` identity holding data roles.

## Debug in VS Code

F5 with the Azure Functions extension runs `func host start` with debugpy attached (`.vscode/launch.json` "Attach to
Python Functions"). Breakpoints work in blueprints too. If the debugger never attaches, check the venv selected in VS Code
matches `.venv` and that `func` is on PATH.

## Unit tests

Call the decorated function's underlying Python function:

```python
# tests/test_orders.py
import azure.functions as func

from function_app import get_order


def test_get_order_returns_id():
    req = func.HttpRequest(method="GET", url="/api/orders/42", body=b"", route_params={"order_id": "42"})
    handler = get_order.build().get_user_function()
    resp = handler(req)
    assert resp.status_code == 200
    assert b'"id": "42"' in resp.get_body()
```

- For blueprint functions import from the blueprint module.
- For Service Bus / queue functions build the message object (`func.ServiceBusMessage(body=b"...")`,
  `func.QueueMessage(body=b"...")`) and pass `func.Out` test doubles:

```python
class FakeOut:
    def __init__(self):
        self.value = None
    def set(self, value):
        self.value = value
```

- Keep business logic in plain functions under `shared/` and test those directly; functions become thin adapters.
- Async functions: run with `pytest-asyncio` or `anyio` and `await handler(req)`.

## Integration tests

- Start `func start` in CI against Azurite (Docker `mcr.microsoft.com/azure-storage/azurite`) and hit endpoints with httpx.
- For FastAPI on Functions, test the FastAPI app directly with its TestClient; the ASGI adapter adds little logic.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| `No job functions found` | Import error in `function_app.py` or a blueprint; blueprint not registered | Run `python -c "import function_app"`; check `register_functions` |
| Function missing after adding a blueprint | Duplicate function name or not registered | Unique names; register the blueprint |
| `ModuleNotFoundError` locally | Package not in the active venv | Activate `.venv`; `pip install -r requirements.txt` |
| `Microsoft.Azure.WebJobs.Extensions.*` not found | No extension bundle in host.json | Add bundle `[4.0.0, 5.0.0)` |
| Storage trigger never fires | Azurite not running / wrong `AzureWebJobsStorage` | Start Azurite or let Core Tools manage it |
| `DefaultAzureCredential failed` locally | Not logged in, wrong tenant, or missing data role | `az login --tenant ...`; assign data role to your user |
| Host startup timeout | Heavy imports at module level | Lazy-import big libraries inside functions |
| HTTP 404 on FastAPI routes | `routePrefix` still `api` | Set `extensions.http.routePrefix` to `""` |

## .funcignore

```
.git*
.venv
.vscode
.azurite
__pycache__
tests
local.settings.json
*.md
```
