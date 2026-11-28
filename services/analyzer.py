"""Аналіз нормалізованих об’єктів Product."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from models.product import Product


@dataclass(frozen=True)
class AnalysisReport:
    """Результат аналізу, спільний для всіх експортерів."""

    product_count: int
    total_value: Decimal
    average_price: Decimal
    most_expensive: Product | None
    categories: dict[str, list[Product]]


class DataAnalyzer:
    """Порахувати показники незалежно від джерела даних."""

    def calculate_total_value(self, products: Sequence[Product]) -> Decimal:
        return sum((product.price for product in products), start=Decimal(0))

    def calculate_average_price(self, products: Sequence[Product]) -> Decimal:
        if not products:
            return Decimal(0)
        return self.calculate_total_value(products) / len(products)

    def get_most_expensive(self, products: Sequence[Product]) -> Product | None:
        return max(products, key=lambda product: product.price, default=None)

    def group_by_category(self, products: Sequence[Product]) -> dict[str, list[Product]]:
        groups: dict[str, list[Product]] = {}
        for product in products:
            groups.setdefault(product.category, []).append(product)
        return groups

    def analyze(self, products: Sequence[Product]) -> AnalysisReport:
        return AnalysisReport(
            product_count=len(products),
            total_value=self.calculate_total_value(products),
            average_price=self.calculate_average_price(products),
            most_expensive=self.get_most_expensive(products),
            categories=self.group_by_category(products),
        )
