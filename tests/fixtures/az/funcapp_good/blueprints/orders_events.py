import asyncio

import azure.functions as func

bp = func.Blueprint()


@bp.service_bus_queue_trigger(arg_name="msg", queue_name="orders", connection="ServiceBus")
async def handle_order(msg: func.ServiceBusMessage) -> None:
    await asyncio.sleep(0)
