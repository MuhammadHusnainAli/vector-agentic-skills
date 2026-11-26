from billing.domain.invoice import Invoice
from catalog.api import ProductView
from ..shared import money

class OrderPlaced:
    invoice: Invoice
