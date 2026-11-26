from dataclasses import dataclass
from sqlalchemy.orm import Mapped
from ..adapters.persistence import OrderRow


@dataclass
class Order:
    id: str
