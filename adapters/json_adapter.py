"""Адаптер масиву товарів у JSON."""

from collections.abc import Generator
import json
from decimal import Decimal

from .base import DataAdapter


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    record: dict[str, object] = {}
    for field, value in pairs:
        if field in record:
            raise ValueError(f"Повторюване поле JSON: {field}.")
        record[field] = value
    return record


class JSONAdapter(DataAdapter):
    """Перетворити масив JSON на записи товарів."""

    def _rows(self) -> Generator[object, None, None]:
        with self.path.open(encoding="utf-8-sig") as stream:
            document = json.load(stream, parse_float=Decimal, object_pairs_hook=_unique_fields)
        yield from self.require_list(document)
