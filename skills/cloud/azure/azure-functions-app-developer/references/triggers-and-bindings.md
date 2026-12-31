# Triggers and Bindings (Python v2 model)

All snippets assume `import azure.functions as func` and either `app = func.FunctionApp()` or `bp = func.Blueprint()`
(same decorators). `connection="X"` refers to app settings named `X` (connection string) or `X__<property>`
(identity-based). Semantics, retries and poison handling per trigger:
[azure-functions-trigger-writer](../../../../programming/backend-apis/azure-functions-trigger-writer/SKILL.md).

## HTTP

```python
@app.route(route="orders", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def create_order(req: func.HttpRequest) -> func.HttpResponse:
    try:
        payload = req.get_json()
    except ValueError:
        return func.HttpResponse("invalid JSON", status_code=400)
    return func.HttpResponse(status_code=202, headers={"Location": f"/api/orders/{payload['id']}"})
```

- Auth levels: `ANONYMOUS`, `FUNCTION` (function or host key in `x-functions-key` header / `code` query), `ADMIN` (master key).
  Keys are a shared secret, not user auth; for users put Easy Auth, API Management or JWT validation in front.
- Route params via `req.route_params`; query via `req.params`; headers via `req.headers`.
- HTTP streaming responses are supported in the v2 model (see the Functions HTTP trigger docs for `azurefunctions-extensions-http-fastapi`).

## Timer

```python
@app.timer_trigger(schedule="0 0 2 * * *", arg_name="timer", run_on_startup=False, use_monitor=True)
def nightly_cleanup(timer: func.TimerRequest) -> None:
    ...
```

NCRONTAB has six fields (seconds first). Times are UTC; `WEBSITE_TIME_ZONE` isn't supported on Flex Consumption.

## Storage queue (trigger and output)

```python
@app.queue_trigger(arg_name="msg", queue_name="thumbnails", connection="Storage")
@app.queue_output(arg_name="done", queue_name="thumbnails-done", connection="Storage")
def make_thumbnail(msg: func.QueueMessage, done: func.Out[str]) -> None:
    done.set(msg.get_body().decode())
```

## Service Bus

```python
@app.service_bus_queue_trigger(arg_name="msg", queue_name="orders", connection="ServiceBus")
def handle_order(msg: func.ServiceBusMessage) -> None:
    order = msg.get_body().decode()
    ...

@app.service_bus_topic_trigger(arg_name="msg", topic_name="events", subscription_name="billing",
                               connection="ServiceBus")
def billing_listener(msg: func.ServiceBusMessage) -> None:
    ...
```

Output: `@app.service_bus_queue_output(arg_name="out", queue_name="shipments", connection="ServiceBus")`.

## Event Hubs (batch)

```python
@app.event_hub_message_trigger(arg_name="events", event_hub_name="telemetry", connection="EventHub",
                               cardinality=func.Cardinality.MANY, consumer_group="$Default")
def ingest(events: list[func.EventHubEvent]) -> None:
    for e in events:
        try:
            process(e.get_body())
        except Exception:
            dead_letter(e)        # never let one bad event fail (and replay or drop) the whole batch
```

## Blob (Event Grid source)

```python
@app.blob_trigger(arg_name="blob", path="uploads/{name}", connection="Storage", source="EventGrid")
def on_upload(blob: func.InputStream) -> None:
    ...
```

Flex Consumption supports only the Event Grid source for blob triggers; create the Event Grid subscription to the
function's webhook (`blobs_extension` system key) as part of deployment.

## Cosmos DB change feed

```python
@app.cosmos_db_trigger(arg_name="docs", database_name="shop", container_name="orders", connection="Cosmos",
                       lease_container_name="leases", create_lease_container_if_not_exists=True)
def on_order_change(docs: func.DocumentList) -> None:
    for doc in docs:
        upsert_projection(doc)    # idempotent upsert
```

## Input bindings and SDK type bindings

```python
import azurefunctions.extensions.bindings.blob as blob   # package: azurefunctions-extensions-bindings-blob

@app.route(route="report/{name}")
@app.blob_input(arg_name="client", path="reports/{name}", connection="Storage")
def get_report(req: func.HttpRequest, client: blob.BlobClient) -> func.HttpResponse:
    return func.HttpResponse(client.download_blob().readall(), mimetype="application/pdf")
```

SDK type bindings hand you real Azure SDK clients (BlobClient, ContainerClient, Service Bus receivers...) instead of bytes;
good for large blobs and streaming.

## Blueprints

```python
# blueprints/orders_events.py
import azure.functions as func

bp = func.Blueprint()

@bp.service_bus_queue_trigger(arg_name="msg", queue_name="orders", connection="ServiceBus")
def handle_order(msg: func.ServiceBusMessage) -> None:
    ...
```

```python
# function_app.py
import azure.functions as func
from blueprints.orders_events import bp as orders_events

app = func.FunctionApp()
app.register_functions(orders_events)     # forgetting this line silently drops every function in the blueprint
```

## Durable Functions

`requirements.txt`: `azure-functions`, `azure-functions-durable`.

```python
import azure.durable_functions as df
import azure.functions as func

app = df.DFApp(http_auth_level=func.AuthLevel.FUNCTION)


@app.route(route="orders/{order_id}/fulfil", methods=["POST"])
@app.durable_client_input(client_name="client")
async def start_fulfilment(req: func.HttpRequest, client) -> func.HttpResponse:
    instance_id = await client.start_new("fulfil_order", None, {"order_id": req.route_params["order_id"]})
    return client.create_check_status_response(req, instance_id)


@app.orchestration_trigger(context_name="context")
def fulfil_order(context: df.DurableOrchestrationContext):
    order = context.get_input()
    reserved = yield context.call_activity("reserve_stock", order)
    charged = yield context.call_activity("charge_card", order)
    return {"reserved": reserved, "charged": charged}


@app.activity_trigger(input_name="order")
def reserve_stock(order: dict) -> bool:
    return True


@app.activity_trigger(input_name="order")
def charge_card(order: dict) -> bool:
    return True
```

Orchestrators must be deterministic: no `datetime.now()` (use `context.current_utc_datetime`), no I/O, no random, no
threads; do all of that in activities. Storage providers on Flex: Azure Storage or Durable Task Scheduler.

## Function naming

The Python function name is the function name unless overridden with `@app.function_name(name="OrdersGet")`.
Names must be unique across the whole app, including all blueprints.
