import azure.functions as func

bp = func.Blueprint()


@bp.route(route="orders", methods=["GET", "POST"], auth_level=func.AuthLevel.FUNCTION)
def orders_api(req: func.HttpRequest) -> func.HttpResponse:
    return func.HttpResponse("ok")


@bp.function_name(name="hourly")
@bp.queue_trigger(arg_name="msg", queue_name="jobs", connection="Storage")
def jobs(msg: func.QueueMessage) -> None:
    pass
