import time

import azure.functions as func
import requests

from blueprints.orders_http import bp as orders_http

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)
app.register_functions(orders_http)

STORAGE = "DefaultEndpointsProtocol=https;AccountName=stordersprod;AccountKey=abcdEFGHijklMNOP0123456789==;EndpointSuffix=core.windows.net"
COUNTER = 0


@app.route(route="orders", methods=["GET"])
async def list_orders(req: func.HttpRequest):
    time.sleep(1)
    data = requests.get("https://example.com/orders", timeout=5)
    return func.HttpResponse(data.text)


@app.timer_trigger(schedule="0 0 * * * *", arg_name="timer", run_on_startup=True)
def hourly(timer: func.TimerRequest) -> None:
    global COUNTER
    COUNTER += 1
