from domain.order import Order
from adapters.web import current_user


class PlaceOrder:
    def execute(self) -> Order: ...
