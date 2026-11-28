"""Вибір адаптера та перетворення записів на об’єкти Product."""

from collections.abc import Iterable, Mapping
from contextlib import closing
from decimal import Decimal, InvalidOperation
import logging
from pathlib import Path

from adapters import DEFAULT_ADAPTERS, DataAdapter
from adapters.base import DataImportError, ProductRecord
from models.product import Product

LOGGER = logging.getLogger(__name__)


class DataImporter:
    """Імпортувати дані через адаптери незалежно від їхнього формату."""

    def __init__(self, adapters: Mapping[str, type[DataAdapter]] | None = None) -> None:
        self._adapters = dict(DEFAULT_ADAPTERS if adapters is None else adapters)

    def import_data(self, adapter: DataAdapter) -> list[Product]:
        products: list[Product] = []
        with closing(adapter.read()) as records:
            for number, record in enumerate(records, start=1):
                try:
                    products.append(self._to_product(record))
                except ValueError as error:
                    raise DataImportError(f"{adapter.path}: запис №{number}: {error}") from error
        LOGGER.info("Імпортовано %d товарів із %s", len(products), adapter.path)
        return products

    def import_files(self, paths: Iterable[Path]) -> list[Product]:
        """Вибрати адаптер за суфіксом і об’єднати записи в порядку файлів."""
        products: list[Product] = []
        for path in paths:
            suffix = path.suffix.lower()
            adapter = self._adapters.get(suffix)
            if adapter is None:
                supported = ", ".join(sorted(self._adapters))
                raise DataImportError(f"{path}: непідтримуваний формат. Доступні: {supported}.")
            products.extend(self.import_data(adapter(path)))
        return products

    @staticmethod
    def _to_product(record: ProductRecord) -> Product:
        raw_id = record["product_id"]
        if isinstance(raw_id, str) and raw_id.strip().isdecimal():
            raw_id = int(raw_id)
        if type(raw_id) is not int or raw_id < 1:
            raise ValueError("product_id має бути додатним цілим числом.")

        name, category = record["name"], record["category"]
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name має бути непорожнім рядком.")
        if not isinstance(category, str) or not category.strip():
            raise ValueError("category має бути непорожнім рядком.")

        value = record["price"]
        if isinstance(value, bool) or not isinstance(value, (Decimal, float, int, str)):
            raise ValueError("price має бути невід’ємним скінченним числом.")
        try:
            price = Decimal(str(value).strip())
        except InvalidOperation as error:
            raise ValueError(f"Некоректне значення price: {value!r}.") from error
        if not price.is_finite() or price < 0:
            raise ValueError("price має бути невід’ємним скінченним числом.")
        return Product(raw_id, name.strip(), price, category.strip())
