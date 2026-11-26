from abc import ABC
from orders import OrderPlaced
from shared.money import Money

class InvoiceRepository(ABC):
    pass

class BillingService:
    def bill(self, event: OrderPlaced) -> Money: ...
