"""Спільний інтерфейс адаптерів та перевірка структури записів."""

from abc import ABC, abstractmethod
from collections.abc import Generator, Mapping, Sequence
from contextlib import closing
from pathlib import Path
from typing import ClassVar, TypedDict, cast


class ProductRecord(TypedDict):
    """Однакова структура запису для всіх форматів."""

    product_id: object
    name: object
    price: object
    category: object


FIELDS = ("product_id", "name", "price", "category")


class DataImportError(ValueError):
    """Неможливо зчитати або перевірити вхідні дані."""


class DataAdapter(ABC):
    """Перетворити документ на послідовність записів товарів."""

    format_errors: ClassVar[tuple[type[Exception], ...]] = ()

    def __init__(self, path: Path) -> None:
        self.path = path

    def read(self) -> Generator[ProductRecord, None, None]:
        """Повернути структурно перевірені записи у порядку джерела."""
        try:
            with closing(self._rows()) as rows:
                for number, row in enumerate(rows, start=1):
                    if not isinstance(row, Mapping):
                        raise ValueError(f"Запис №{number}: очікувався об’єкт товару.")
                    try:
                        self.validate_columns(tuple(row))
                    except ValueError as error:
                        raise ValueError(f"Запис №{number}: {error}") from error
                    yield cast(ProductRecord, row)
        except (OSError, ValueError, *self.format_errors) as error:
            raise DataImportError(f"{self.path}: {error}") from error

    @abstractmethod
    def _rows(self) -> Generator[object, None, None]:
        """Прочитати записи у форматі конкретного джерела."""

    @staticmethod
    def validate_columns(columns: Sequence[object]) -> None:
        """Перевірити поля таблиці або окремого запису."""
        missing = [field for field in FIELDS if field not in columns]
        if missing:
            raise ValueError("Відсутні обов’язкові поля: " + ", ".join(missing))
        if len(columns) != len(FIELDS) or any(field not in FIELDS for field in columns):
            raise ValueError("Очікуються лише поля " + ", ".join(FIELDS) + " без повторів.")

    @staticmethod
    def require_list(document: object) -> list[object]:
        """Перевірити, що документ містить список записів."""
        if not isinstance(document, list):
            raise ValueError("На верхньому рівні очікується список товарів.")
        return document
