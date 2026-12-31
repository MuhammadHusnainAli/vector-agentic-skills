# Contract, Streaming, MCP and CI Tests

## OpenAPI contract snapshot

```python
# tests/contract/test_openapi.py
import json
from pathlib import Path

from app.main import app

SNAPSHOT = Path(__file__).parent.parent / "snapshots" / "openapi.json"


def test_openapi_matches_snapshot():
    current = app.openapi()
    if not SNAPSHOT.exists():
        SNAPSHOT.write_text(json.dumps(current, indent=2, sort_keys=True))
    assert current == json.loads(SNAPSHOT.read_text()), "API contract changed: review, then refresh the snapshot"
```

In CI, also diff the branch's spec against `main` for breaking changes:

```bash
python -c "import json; from app.main import app; print(json.dumps(app.openapi()))" > /tmp/new.json
git show origin/main:tests/snapshots/openapi.json > /tmp/old.json
python skills/programming/backend-apis/rest-api-versioning-strategist/scripts/openapi_diff.py /tmp/old.json /tmp/new.json
```

## Property-based testing with Schemathesis

```python
import schemathesis

from app.main import app

schema = schemathesis.openapi.from_asgi("/openapi.json", app)


@schema.parametrize()
def test_api_conforms(case):
    case.call_and_validate()     # no 5xx, responses match the documented schemas
```

Run it in a dedicated CI job (it is slower), with auth overridden, against a seeded database. It finds 500s on
unexpected input and responses that violate `response_model`.

## Behaviour changes to cover when upgrading FastAPI

| Since | Change | Test |
|-------|--------|------|
| 0.132 | JSON bodies require a JSON `Content-Type` | `client.post(url, content=raw_json)` without the header returns 422 (body treated as a string); `strict_content_type=False` restores the old behaviour |
| 0.147-0.162 | Form handling: empty strings = missing, unselected files = missing, omitted booleans use defaults | Submit forms with empty fields and unchecked boxes |
| 0.148 | Defaults for omitted parameters are not validated unless `validate_default=True` | Validators that normalise defaults |
| 0.151 | Explicit JSON `null` differs from omitted | `{"count": null}` vs `{}` |
| 0.152 | Header model errors report header names (`x-token`) | Error `loc` assertions |
| 0.155 | Unknown kwargs on `Query()`/`Body()` raise `TypeError` | Import the app in a test (fails fast) |
| 0.160 | Parameter model `extra` applies to sibling fields | `extra="forbid"` models with other params |
| 0.164 | `max_body_size` (413) | Oversize upload test |
| 0.170 | Automatic `HEAD` for `GET` routes | `client.head(url)` returns 200 without a body |

## Streaming

```python
def test_sse_tokens(client, fake_llm):
    fake_llm.tokens = ["Hel", "lo"]
    with client.stream("POST", "/chat/completions", json={"messages": []}) as r:
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        data = [line.removeprefix("data: ") for line in r.iter_lines() if line.startswith("data: ")]
    assert data == ['{"text":"Hel"}', '{"text":"lo"}', "[DONE]"]


def test_jsonl_export(client):
    r = client.get("/orders/export")
    assert r.headers["content-type"] == "application/jsonl"
    assert len(r.text.splitlines()) == 3


def test_stream_stops_upstream_on_disconnect(client, fake_llm):
    with client.stream("POST", "/chat/completions", json={"messages": []}) as r:
        next(r.iter_lines())                  # read one event, then leave
    assert fake_llm.closed
```

## WebSockets

```python
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect


def test_ws_rejects_without_token(client):
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws"):
            pass
    assert exc.value.code == 1008


def test_ws_roundtrip(client, token):
    with client.websocket_connect(f"/ws?token={token}") as ws:
        ws.send_json({"type": "say", "room": "r1", "text": "hi"})
        assert ws.receive_json() == {"type": "said", "room": "r1", "text": "hi", "user": "alice"}
```

## MCP tools

In memory (fast, no auth): `async with fastmcp.Client(mcp) as c: await c.call_tool("check_stock", {...})`.
Through the full app with auth and middleware: FastMCP `StreamableHttpTransport` with `StreamingASGITransport(app)`
and `run_asgi_lifespan(app)`. Official SDK: `async with mcp.Client(server, raise_exceptions=True)`. Full examples:
[fastapi-mcp-server-builder](../../fastapi-mcp-server-builder/SKILL.md).

Assert that tools are listed with the expected names and schemas (a renamed tool breaks every client config), and
that a call without a token fails.

## CI gates

```yaml
# .github/workflows/test.yml (job steps)
- run: uv sync --locked
- run: uv run ruff check . && uv run ty check
- run: uv run pytest -n auto --cov=app --cov-branch --cov-report=xml --cov-fail-under=85
- run: uv run python skills/.../route_test_gap.py src/app tests --min 100   # or vendor the script into tools/
- run: uv run pytest tests/contract -p no:xdist
```

| Gate | Threshold |
|------|-----------|
| Line coverage | >= 85% (raise over time; never lower) |
| Route gap | 100% of public routes have a test |
| Contract | Snapshot equal, or diff reviewed; no BCxxx errors without a version bump |
| Duration | API + unit suite under 60 s; integration in a separate job |
| Network | `pytest-socket --disable-socket --allow-unix-socket` for unit/API jobs |
