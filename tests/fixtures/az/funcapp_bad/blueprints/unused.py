import azure.functions as func

reports = func.Blueprint()


@reports.route(route="reports", methods=["GET"], auth_level=func.AuthLevel.FUNCTION)
def reports_list(req: func.HttpRequest) -> func.HttpResponse:
    return func.HttpResponse("[]")
