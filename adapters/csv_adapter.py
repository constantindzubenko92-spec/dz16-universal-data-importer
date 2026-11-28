"""Адаптер табличних CSV-даних."""

import csv
from collections.abc import Generator

from .base import DataAdapter


class CSVAdapter(DataAdapter):
    """Перетворити рядки CSV із заголовком на записи."""

    format_errors = (csv.Error,)

    def _rows(self) -> Generator[object, None, None]:
        with self.path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            self.validate_columns(reader.fieldnames or [])
            yield from reader
