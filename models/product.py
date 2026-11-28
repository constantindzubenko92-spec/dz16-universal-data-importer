"""Модель товару, незалежна від формату джерела."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Product:
    """Товар з ідентифікатором, назвою, ціною та категорією."""

    product_id: int
    name: str
    price: Decimal
    category: str
